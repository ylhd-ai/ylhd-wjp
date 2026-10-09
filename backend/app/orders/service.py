"""Order business logic with user-isolation filtering."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, exists, false
from sqlalchemy.orm import selectinload
from app.orders.models import InquiryEditorSession, InquiryFile, InquiryFileEvent, InquiryFileVersion, Order, OrderHistory
from app.orders.filters import week_cond, month_cond
from app.auth.models import User, NodeTransition
from app.workflow.level_models import OrderStageAssignee

from app.workflow.config_service import get_order_stage_rule
from app.workflow.config_models import StageSlaRule, WorkflowStageRule, WorkflowStageRuleAssignee
from app.workflow import reminder_service
from app.workflow.inquiry_stages import MATERIAL_KITTING_CONFIRMED, STAGES, get_stage
from app.orders.dashboard_filters import delivery_risk_condition, month_new_condition, stage_overdue_condition
from app.orders import files as inquiry_files
from app.notifications import outbox as notif_outbox
from app.dashboard import models as _dashboard_models  # noqa: F401 - registers history mirroring
from app.erp.models import ErpOrderBinding
from app.workflow.graph import build_workflow, NODES
from app.workflow.state import OrderState


# 鈹€鈹€ Order number generator 鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€

def _generate_order_no() -> str:
    """Generate unique order number: PO-YYYYMMDD-XXXX."""
    now = datetime.utcnow()
    return f"PO-{now.strftime('%Y%m%d')}-{now.microsecond:04d}"


async def _is_stage_assignee(db: AsyncSession, user: User, stage_code: str) -> bool:
    if user.role == "admin":
        return True
    result = await db.execute(
        select(OrderStageAssignee.id).where(
            OrderStageAssignee.stage_code == stage_code,
            OrderStageAssignee.user_id == user.id,
        ).limit(1)
    )
    return result.scalar_one_or_none() is not None


def _ensure_order_is_active(order: Order) -> None:
    """Prevent normal actions while the business lifecycle is paused/ended."""
    if order.status == "paused":
        raise ValueError("订单已暂停，恢复后才能继续流转")
    if order.status == "terminated":
        raise ValueError("订单已终止，仅管理员恢复后才能继续流转")
    if order.status == "completed":
        raise ValueError("订单已结案完成，不能继续流转")


def can_edit_basic_info(order: Order, user: User) -> bool:
    """Return whether the user may edit the order summary fields."""
    return user.role == "admin"


async def update_order_basic_info(
    db: AsyncSession,
    order: Order,
    user: User,
    customer_name: str,
    customer_level: Optional[str] = None,
    quantity: Optional[float] = None,
) -> Order:
    """Update customer, customer level, and quantity without changing workflow state."""
    if not await can_operate_order(db, order, user):
        raise PermissionError("仅当前节点处理人或管理员可以修改订单基本信息")

    customer_name = (customer_name or "").strip()
    customer_level = (customer_level or "").strip() or None
    if not customer_name:
        raise ValueError("客户名称不能为空")
    if quantity is not None and quantity < 0:
        raise ValueError("数量不能小于0")

    order.customer_name = customer_name
    order.customer_level = customer_level
    order.quantity = quantity
    await db.flush()
    return order


async def change_order_lifecycle(
    db: AsyncSession, order: Order, user: User, action: str, comment: str = ""
) -> Order:
    """Pause, resume, terminate, or restore an order with an auditable action."""
    action = (action or "").strip()
    is_admin = user.role == "admin"
    if not await can_operate_order(db, order, user):
        raise PermissionError("仅当前节点处理人或管理员可以操作订单生命周期")
    if action == "pause":
        if order.status not in ("pending", "in_progress"):
            raise ValueError("仅进行中的订单可以暂停")
        order.status = "paused"
    elif action == "resume":
        if order.status != "paused":
            raise ValueError("仅已暂停的订单可以恢复")
        order.status = "in_progress"
    elif action == "terminate":
        if order.status not in ("pending", "in_progress", "paused"):
            raise ValueError("当前订单不能终止")
        order.status = "terminated"
    elif action == "restore":
        if not is_admin:
            raise PermissionError("仅管理员可以恢复已终止的订单")
        if order.status != "terminated":
            raise ValueError("仅已终止的订单可以恢复")
        order.status = "in_progress"
    else:
        raise ValueError("不支持的订单生命周期操作")
    order.version += 1
    db.add(OrderHistory(
        order_id=order.id,
        from_node=order.current_node_id,
        to_node=order.current_node_id,
        from_stage_code=order.current_stage_code,
        to_stage_code=order.current_stage_code,
        action=f"lifecycle_{action}",
        operator_id=user.id,
        comment=(comment or "").strip() or None,
    ))
    await db.flush()
    return order


async def update_project_no(db: AsyncSession, order: Order, user: User, project_no: str) -> Order:
    rule = await _get_current_runtime_rule(db, order)
    if not rule.requires_project_no:
        raise ValueError("当前节点未配置立项号维护")
    if not await _is_runtime_rule_assignee(rule, user):
        raise PermissionError("您不是当前资料节点的处理人")
    project_no = (project_no or "").strip()
    if not project_no:
        raise ValueError("立项号不能为空")
    order.project_no = project_no
    db.add(OrderHistory(
        order_id=order.id,
        from_node=order.current_node_id,
        to_node=order.current_node_id,
        from_stage_code=order.current_stage_code,
        to_stage_code=order.current_stage_code,
        action="project_update",
        operator_id=user.id,
        comment=f"更新立项号：{project_no}",
    ))
    await db.flush()
    return order


async def _get_current_runtime_rule(db: AsyncSession, order: Order):
    try:
        return await get_order_stage_rule(db, order)
    except LookupError as exc:
        raise ValueError("当前订单未配置可用的流程规则") from exc


async def _is_runtime_rule_assignee(rule, user: User) -> bool:
    return user.role == "admin" or user.id in rule.assignee_user_ids


def _select_configured_target(targets: set[str], requested_target: str | None, action: str) -> str:
    requested_target = (requested_target or "").strip() or None
    if requested_target:
        if requested_target not in targets:
            raise ValueError(f"当前节点未配置该{action}目标")
        return requested_target
    if len(targets) == 1:
        return next(iter(targets))
    if not targets:
        raise ValueError(f"当前节点未配置{action}目标")
    raise ValueError(f"当前节点存在多个{action}目标，请明确选择")


async def _get_rule_for_stage(db: AsyncSession, order: Order, stage_code: str):
    lookup_order = SimpleNamespace(
        current_stage_code=stage_code,
    )
    try:
        rule = await get_order_stage_rule(db, lookup_order)
        if rule.enabled and "manual" in rule.completion_modes:
            active_count = await db.scalar(
                select(func.count(User.id)).where(
                    User.id.in_(rule.assignee_user_ids),
                    User.is_active.is_(True),
                    User.wecom_status == 1,
                )
            ) or 0
            if active_count == 0:
                raise ValueError("目标流程节点未配置有效处理人，完成交接后才能继续流转")
        return rule
    except LookupError as exc:
        raise ValueError("完成目标未配置可用的流程规则") from exc


async def complete_inquiry_stage(
    db: AsyncSession,
    order: Order,
    user: User,
    target_stage_code: str | None = None,
    transition_key: str | None = None,
) -> Order:
    stage = get_stage(order.current_stage_code)
    if stage is None:
        raise ValueError("当前节点不在固定流程目录中")
    _ensure_order_is_active(order)
    rule = await _get_current_runtime_rule(db, order)
    if not rule.enabled:
        raise ValueError("当前节点已停用")
    if "manual" not in rule.completion_modes:
        raise ValueError("当前节点未配置人工完成")
    if stage.code == "erp_order_submitted":
        binding = (await db.execute(
            select(ErpOrderBinding).where(ErpOrderBinding.order_id == order.id)
        )).scalar_one_or_none()
        if binding is None:
            raise ValueError("请先选择并绑定金蝶销售订单，再完成本节点")
    if not await _is_runtime_rule_assignee(rule, user):
        raise PermissionError("您不是当前资料节点的处理人")
    if rule.file_policy in {"edit_existing", "edit"}:
        sessions = (await db.execute(
            select(InquiryEditorSession).where(InquiryEditorSession.order_id == order.id)
        )).scalars().all()
        if any(session.is_open or session.has_unsaved_changes or session.last_error for session in sessions):
            raise ValueError("存在未完成的在线编辑，请关闭编辑器并等待文件保存完成后再流转")
    if rule.requires_project_no and not (order.project_no or "").strip():
        raise ValueError("当前节点流转前必须填写立项号")
    transition_key = (transition_key or "").strip() or None
    configured_targets = (
        rule.special_targets.get(transition_key, set()) if transition_key else rule.complete_targets
    )
    action_name = transition_key or "complete"
    target_code = _select_configured_target(configured_targets, target_stage_code, "完成")
    next_stage = get_stage(target_code)
    if next_stage is None:
        raise ValueError("完成目标不在固定流程目录中")
    next_rule = await _get_rule_for_stage(db, order, next_stage.code)
    order.current_stage_code = next_stage.code
    order.current_node_id = next_stage.parent_node_id
    order.current_stage_entered_at = datetime.now(timezone.utc).replace(tzinfo=None)
    order.status = "completed" if "auto" in next_rule.completion_modes and not next_rule.complete_targets else "in_progress"
    order.version += 1
    if next_stage.code == MATERIAL_KITTING_CONFIRMED:
        binding = (
            await db.execute(
                select(ErpOrderBinding).where(ErpOrderBinding.order_id == order.id)
            )
        ).scalar_one_or_none()
        if binding is not None:
            binding.last_material_sync_at = binding.next_sync_at = binding.sync_lock_until = None
            binding.material_ready_at = None
    db.add(OrderHistory(
        order_id=order.id,
        from_node=stage.parent_node_id,
        to_node=next_stage.parent_node_id,
        from_stage_code=stage.code,
        to_stage_code=next_stage.code,
        action=f"stage_{action_name}",
        operator_id=user.id,
        comment=f"{stage.label} → {next_stage.label}",
    ))
    if rule.file_policy in {"view", "edit_existing", "upload", "edit"} and next_rule.file_policy == "none":
        await inquiry_files.archive_inquiry_folder(db, order, user)
    await db.flush()
    return order


async def advance_from_mes(
    db: AsyncSession,
    order: Order,
    expected_stage: str,
    next_stage: str,
    reason: str,
) -> bool:
    """Advance a MES-controlled stage after all linked workorders are terminal."""
    if order.current_stage_code != expected_stage:
        return False
    stage = get_stage(next_stage)
    if stage is None:
        raise ValueError("MES 自动流转目标节点不存在")
    from_stage = get_stage(expected_stage)
    if from_stage is None:
        return False
    order.current_stage_code = next_stage
    order.current_node_id = stage.parent_node_id
    order.status = "in_progress"
    order.version += 1
    order.current_stage_entered_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.add(OrderHistory(
        order_id=order.id,
        from_node=from_stage.parent_node_id,
        to_node=stage.parent_node_id,
        from_stage_code=expected_stage,
        to_stage_code=next_stage,
        action="mes_sync_transition",
        operator_id=None,
        comment=reason,
    ))
    await db.flush()
    return True


async def reject_inquiry_stage(
    db: AsyncSession, order: Order, user: User, comment: str, target_stage_code: str | None = None
) -> Order:
    """Reject to an administrator-configured target for the current node."""
    stage = get_stage(order.current_stage_code)
    if stage is None:
        raise ValueError("当前节点不在固定流程目录中")
    _ensure_order_is_active(order)
    rule = await _get_current_runtime_rule(db, order)
    if not rule.enabled:
        raise ValueError("当前节点已停用")
    if not await _is_runtime_rule_assignee(rule, user):
        raise PermissionError("您不是当前资料节点的处理人")
    comment = (comment or "").strip()
    if not comment:
        raise ValueError("驳回原因不能为空")
    target_code = _select_configured_target(rule.reject_targets, target_stage_code, "驳回")
    previous_stage = get_stage(target_code)
    if previous_stage is None:
        raise ValueError("驳回目标不在固定流程目录中")
    order.current_stage_code = previous_stage.code
    order.current_node_id = previous_stage.parent_node_id
    order.current_stage_entered_at = datetime.now(timezone.utc).replace(tzinfo=None)
    order.status = "in_progress"
    order.version += 1
    db.add(OrderHistory(
        order_id=order.id,
        from_node=stage.parent_node_id,
        to_node=previous_stage.parent_node_id,
        from_stage_code=stage.code,
        to_stage_code=previous_stage.code,
        action="stage_reject",
        operator_id=user.id,
        comment=comment,
    ))
    await db.flush()
    return order


def can_delete_inquiry_file(file: InquiryFile, user: User) -> bool:
    return file.deleted_at is None and file.uploaded_by == user.id


async def create_inquiry(
    db: AsyncSession,
    inquiry_no: str,
    customer_name: str,
    uploads: list,
    user: User,
    *,
    customer_level: Optional[str] = None,
    quantity: Optional[float] = None,
) -> Order:
    """Create an inquiry and immediately enter the next material update stage."""
    if not user.can_create_orders:
        raise ValueError("没有询案发起权限")
    inquiry_no = (inquiry_no or "").strip()
    customer_name = (customer_name or "").strip()
    customer_level = (customer_level or "").strip() or None
    if not inquiry_no:
        raise ValueError("询案号不能为空")
    if not customer_name:
        raise ValueError("客户名称不能为空")
    if not uploads:
        raise ValueError("至少上传一个附件")
    if quantity is not None and quantity < 0:
        raise ValueError("数量不能小于0")
    if await db.scalar(select(Order.id).where(Order.inquiry_no == inquiry_no).limit(1)):
        raise ValueError("询案号已存在")
    order = Order(
        order_no=_generate_order_no(),
        inquiry_no=inquiry_no,
        customer_name=customer_name,
        customer_level=customer_level,
        quantity=quantity,
        current_node_id=1,
        current_stage_code="inquiry_start",
        current_stage_entered_at=datetime.now(timezone.utc).replace(tzinfo=None),
        status="in_progress",
        created_by=user.id,
    )
    db.add(order)
    await db.flush()
    rule = await _get_current_runtime_rule(db, order)
    if rule.file_policy not in {"upload", "edit"}:
        raise ValueError("询案发起节点未配置文件上传权限")
    for upload in uploads:
        await inquiry_files.store_uploaded_file(db, order, upload, user, file_policy=rule.file_policy)
    stage = get_stage(order.current_stage_code)
    if stage is None or stage.next_code is None:
        raise ValueError("询案发起节点未配置下一个节点")
    next_stage = get_stage(stage.next_code)
    if next_stage is None:
        raise ValueError("询案发起的下一个节点不存在")
    next_rule = await _get_rule_for_stage(db, order, next_stage.code)
    order.current_stage_code = next_stage.code
    order.current_node_id = next_stage.parent_node_id
    order.current_stage_entered_at = datetime.now(timezone.utc).replace(tzinfo=None)
    order.status = "completed" if "auto" in next_rule.completion_modes and not next_rule.complete_targets else "in_progress"
    order.version += 1
    db.add(OrderHistory(
        order_id=order.id,
        from_node=stage.parent_node_id,
        to_node=next_stage.parent_node_id,
        from_stage_code=stage.code,
        to_stage_code=next_stage.code,
        action="submit",
        operator_id=user.id,
        comment=f"{stage.label} → {next_stage.label}",
    ))
    if rule.file_policy in {"view", "edit_existing", "upload", "edit"} and next_rule.file_policy == "none":
        await inquiry_files.archive_inquiry_folder(db, order, user)
    await db.flush()
    return order


async def can_edit_inquiry_files(db: AsyncSession, order: Order, user: User) -> bool:
    if order.status not in ("pending", "in_progress"):
        return False
    try:
        rule = await _get_current_runtime_rule(db, order)
    except ValueError:
        return False
    return rule.enabled and rule.file_policy in {"edit_existing", "edit"} and await _is_runtime_rule_assignee(rule, user)


async def can_upload_inquiry_files(db: AsyncSession, order: Order, user: User) -> bool:
    if order.status not in ("pending", "in_progress"):
        return False
    try:
        rule = await _get_current_runtime_rule(db, order)
    except ValueError:
        return False
    return rule.enabled and rule.file_policy in {"upload", "edit"} and await _is_runtime_rule_assignee(rule, user)


async def can_handle_current_inquiry_stage(db: AsyncSession, order: Order, user: User) -> bool:
    """Whether a user is the configured handler of the current material stage."""
    if order.status not in ("pending", "in_progress"):
        return False
    try:
        rule = await _get_current_runtime_rule(db, order)
    except ValueError:
        return False
    return rule.enabled and "manual" in rule.completion_modes and await _is_runtime_rule_assignee(rule, user)


async def can_reject_current_inquiry_stage(db: AsyncSession, order: Order, user: User) -> bool:
    if order.status not in ("pending", "in_progress"):
        return False
    try:
        rule = await _get_current_runtime_rule(db, order)
    except ValueError:
        return False
    return rule.enabled and bool(rule.reject_targets) and await _is_runtime_rule_assignee(rule, user)


# 鈹€鈹€ User isolation helpers 鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€

async def _get_allowed_transitions(
    db: AsyncSession, from_node: int
) -> list[int]:
    """Return all valid target nodes from a given node."""
    result = await db.execute(
        select(NodeTransition.to_node)
        .where(NodeTransition.from_node == from_node)
        .order_by(NodeTransition.id.asc())
    )
    return [row[0] for row in result.all()]


def _forward_skipped_nodes(from_node: int, to_node: int) -> list[int]:
    """Return workflow nodes crossed by a forward jump."""
    if to_node <= from_node:
        return []
    return [
        node_id
        for node_id in sorted(NODES)
        if from_node < node_id < to_node
    ]


def _record_skipped_nodes(
    db: AsyncSession,
    order_id: int,
    from_node: int,
    to_node: int,
    operator_id: int,
) -> None:
    """Persist an explicit audit record for every node crossed by a jump."""
    for skipped_node in _forward_skipped_nodes(from_node, to_node):
        db.add(OrderHistory(
            order_id=order_id,
            from_node=skipped_node,
            to_node=to_node,
            action="skip",
            operator_id=operator_id,
            comment=f"从节点{from_node}直接流转至节点{to_node}，跳过此节点",
        ))


# ── Current-stage access helpers ────────────────────────────────────────────

async def _can_access_order(db: AsyncSession, order: Order, user: User) -> bool:
    """Return whether a user owns or is assigned to the current workflow stage."""
    if user.role == "developer_admin":
        return False
    if user.role == "admin" or order.created_by == user.id:
        return True
    try:
        rule = await _get_current_runtime_rule(db, order)
    except ValueError:
        return False
    return rule.enabled and user.id in rule.assignee_user_ids


async def _can_view_order(db: AsyncSession, order: Order, user: User) -> bool:
    """Return whether a business user may inspect an order and its history."""
    del db, order
    return user.role in {"admin", "user", "viewer", "approver"}


async def can_operate_order(db: AsyncSession, order: Order, user: User) -> bool:
    """Return whether the user is an active current-stage operator."""
    if user.role == "admin":
        return True
    if user.role == "developer_admin":
        return False
    try:
        rule = await _get_current_runtime_rule(db, order)
    except ValueError:
        return False
    return rule.enabled and user.id in rule.assignee_user_ids


def _apply_user_filter(stmt, user: User):
    """Allow business users to browse all orders; mutations remain restricted elsewhere."""
    if user.role == "developer_admin":
        return stmt.where(false())
    if user.role not in {"admin", "user", "viewer", "approver"}:
        return stmt.where(false())
    return stmt

async def create_order(db: AsyncSession, data: dict, user: User) -> Order:
    """Create a legacy order at the first workflow stage."""
    if not user.can_create_orders:
        raise ValueError("没有订单录入权限")
    order = Order(
        order_no=_generate_order_no(),
        customer_name=data["customer_name"],
        product_desc=data.get("product_desc"),
        amount=data.get("amount", 0.0),
        delivery_date=data.get("delivery_date"),
        current_node_id=1,
        current_stage_entered_at=datetime.now(timezone.utc).replace(tzinfo=None),
        status="in_progress",
        created_by=user.id,
    )
    db.add(order)
    await db.flush()
    db.add(OrderHistory(order_id=order.id, from_node=0, to_node=1, action="submit", operator_id=user.id, comment="订单创建"))
    await db.refresh(order)
    return order

async def get_my_transition_history(
    db: AsyncSession,
    user: User,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict], int]:
    """Return only this user's material-stage completion and rejection records."""
    result = await db.execute(
        select(OrderHistory, Order, User.display_name.label("operator_name"))
        .join(Order, Order.id == OrderHistory.order_id)
        .outerjoin(User, User.id == OrderHistory.operator_id)
        .where(
            OrderHistory.operator_id == user.id,
            OrderHistory.action.in_(("stage_complete", "stage_reject")),
        )
        .order_by(OrderHistory.created_at.desc(), OrderHistory.id.desc())
    )
    records = []
    for history, order, operator_name in result.all():
        stage = get_stage(history.from_stage_code)
        legacy_stage_label = {
            "rd_material_confirm": "研发资料确认",
        }.get(history.from_stage_code)
        records.append({
            "id": history.id,
            "order_id": order.id,
            "project_no": order.project_no,
            "inquiry_no": order.inquiry_no,
            "customer_name": order.customer_name,
            "stage_name": legacy_stage_label or (stage.label if stage else (history.from_stage_code or "未知资料节点")),
            "operator_name": operator_name,
            "action": history.action,
            "comment": history.comment,
            "created_at": history.created_at,
        })
    total = len(records)
    start = (page - 1) * page_size
    return records[start:start + page_size], total

_TRANSITION_ACTION_LABELS = {
    "submit": "新订单录入",
    "stage_complete": "节点完成",
    "stage_reject": "节点驳回",
    "skip": "跳过节点",
    "erp_binding": "ERP 绑定",
    "erp_sync_transition": "ERP 同步",
    "mes_sync_transition": "MES 同步",
    "project_update": "项目资料更新",
    "lifecycle_pause": "订单暂停",
    "lifecycle_resume": "订单恢复",
    "lifecycle_terminate": "订单终止",
    "lifecycle_restore": "订单恢复",
}


_PHASE_LABELS = {
    1: "询案阶段",
    2: "立项开发阶段",
    3: "PMC 阶段",
    4: "生产阶段",
    5: "出货阶段",
    6: "结案完成阶段",
}
def _history_node_label(node_id: int | None) -> str | None:
    if not node_id:
        return None
    return NODES.get(node_id, {}).get("label", f"节点{node_id}")


def _history_stage_label(stage_code: str | None) -> str | None:
    stage = get_stage(stage_code)
    return stage.label if stage else None


def _history_comment(comment: str | None, from_label: str | None, to_label: str | None) -> str | None:
    """Hide generated transition text; keep real operator opinions visible."""
    if not comment:
        return None
    normalized = " ".join(comment.split())
    generated = " ".join(f"{from_label} → {to_label}".split()) if from_label and to_label else ""
    return None if generated and normalized == generated else comment


async def get_transition_history(
    db: AsyncSession,
    *,
    page: int = 1,
    page_size: int = 50,
    search: str | None = None,
    action: str | None = None,
    operator_id: int | None = None,
    phase: int | None = None,
) -> tuple[list[dict], int]:
    """Return paginated workflow operations across every business order."""
    conditions = []
    normalized_search = (search or "").strip()
    if normalized_search:
        like = f"%{normalized_search}%"
        conditions.append(or_(
            Order.inquiry_no.ilike(like),
            Order.project_no.ilike(like),
            Order.order_no.ilike(like),
            Order.customer_name.ilike(like),
        ))
    if action:
        conditions.append(OrderHistory.action == action.strip())
    if operator_id:
        conditions.append(OrderHistory.operator_id == operator_id)
    if phase:
        conditions.append(or_(OrderHistory.from_node == phase, OrderHistory.to_node == phase))

    count_stmt = select(func.count(OrderHistory.id)).join(Order, Order.id == OrderHistory.order_id)
    if conditions:
        count_stmt = count_stmt.where(*conditions)
    total = int(await db.scalar(count_stmt) or 0)

    stmt = (
        select(OrderHistory, Order, User.display_name.label("operator_name"))
        .join(Order, Order.id == OrderHistory.order_id)
        .outerjoin(User, User.id == OrderHistory.operator_id)
        .order_by(OrderHistory.created_at.desc(), OrderHistory.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    if conditions:
        stmt = stmt.where(*conditions)
    result = await db.execute(stmt)
    records = []
    for history, order, operator_name in result.all():
        from_stage = get_stage(history.from_stage_code)
        to_stage = get_stage(history.to_stage_code)
        stage = from_stage or to_stage
        phase_id = stage.parent_node_id if stage else (history.from_node or history.to_node)
        phase_name = _PHASE_LABELS.get(phase_id, f"阶段 {phase_id}" if phase_id else "未知阶段")
        from_stage_label = _history_stage_label(history.from_stage_code) or _history_node_label(history.from_node)
        to_stage_label = _history_stage_label(history.to_stage_code) or _history_node_label(history.to_node)
        records.append({
            "id": history.id,
            "order_id": order.id,
            "phase_id": phase_id,
            "phase_name": phase_name,
            "project_no": order.project_no,
            "inquiry_no": order.inquiry_no,
            "customer_name": order.customer_name,
            "from_node": history.from_node,
            "to_node": history.to_node,
            "from_node_label": from_stage_label,
            "to_node_label": to_stage_label,
            "from_stage_label": from_stage_label,
            "to_stage_label": to_stage_label,
            "stage_name": phase_name,
            "action": history.action,
            "action_label": _TRANSITION_ACTION_LABELS.get(history.action, history.action),
            "operator_name": operator_name,
            "comment": _history_comment(history.comment, from_stage_label, to_stage_label),
            "created_at": history.created_at,
        })
    return records, total

async def get_order(db: AsyncSession, order_id: int) -> Optional[Order]:
    """Get a single order by ID."""
    result = await db.execute(select(Order).where(Order.id == order_id))
    return result.scalar_one_or_none()


async def get_my_tasks(db: AsyncSession, user: User) -> list[dict]:
    """Return workflow stages that the current user is responsible for handling."""
    if user.role == "developer_admin":
        return []
    result = await db.execute(select(Order).where(Order.status.in_(("pending", "in_progress"))).order_by(Order.updated_at, Order.id))
    orders = result.scalars().all()
    sla_result = await db.execute(select(StageSlaRule))
    sla_by_stage = {rule.stage_code: rule for rule in sla_result.scalars().all()}
    tasks: list[dict] = []
    for order in orders:
        if not await _can_access_order(db, order, user):
            continue
        try:
            rule = await _get_current_runtime_rule(db, order)
        except ValueError:
            continue
        if not rule.enabled or "manual" not in rule.completion_modes:
            continue
        stage = get_stage(order.current_stage_code)
        if stage is None:
            continue
        arrived_at = order.current_stage_entered_at or order.updated_at or order.created_at
        sla_rule = sla_by_stage.get(stage.code)
        deadline_at = None
        if sla_rule and arrived_at:
            snapshot, _calendar = await reminder_service.get_or_create_stage_sla_snapshot(
                db,
                order,
                sla_rule,
                arrived_at.replace(tzinfo=None),
            )
            deadline_at = snapshot.deadline_at
        tasks.append({"id": f"stage-{order.id}-{stage.code}", "task_type": "stage", "order_id": order.id, "inquiry_no": order.inquiry_no, "project_no": order.project_no, "customer_name": order.customer_name, "current_node_id": order.current_node_id, "stage_code": stage.code, "stage_name": stage.label, "arrived_at": arrived_at, "deadline_at": deadline_at, "project_no_required": rule.requires_project_no})
    return tasks

async def list_orders(
    db: AsyncSession,
    user: User,
    page: int = 1,
    page_size: int = 20,
    status_filter: Optional[str] = None,
    node_filter: Optional[int] = None,
    search: Optional[str] = None,
    filter_type: Optional[str] = None,
    my_nodes_only: bool = False,
    stage_filter: Optional[str] = None,
    handler_filter: Optional[int] = None,
) -> tuple[list[Order], int]:
    """List orders within the current user's owner-or-stage-assignee scope."""
    stmt = select(Order, User.display_name.label("creator_name")).outerjoin(
        User, Order.created_by == User.id
    )
    if status_filter:
        stmt = stmt.where(Order.status == status_filter)
    if node_filter:
        stmt = stmt.where(Order.current_node_id == node_filter)
    if stage_filter:
        stmt = stmt.where(Order.current_stage_code == stage_filter)
    if handler_filter:
        stmt = stmt.where(
            exists(
                select(1)
                .select_from(WorkflowStageRuleAssignee)
                .join(WorkflowStageRule, WorkflowStageRule.id == WorkflowStageRuleAssignee.stage_rule_id)
                .where(
                    WorkflowStageRuleAssignee.user_id == handler_filter,
                    WorkflowStageRule.stage_code == Order.current_stage_code,
                    WorkflowStageRule.enabled.is_(True),
                )
            )
        )
    if search:
        pattern = f"%{search}%"
        stmt = stmt.where(
            or_(
                Order.inquiry_no.ilike(pattern),
                Order.project_no.ilike(pattern),
                Order.customer_name.ilike(pattern),
            )
        )
    if filter_type == "pending_tasks":
        stmt = stmt.where(Order.status.in_(("pending", "in_progress")))
    elif filter_type == "today_new":
        stmt = stmt.where(func.date(Order.created_at) == func.current_date())
    elif filter_type == "in_progress":
        stmt = stmt.where(Order.status.in_(("pending", "in_progress")))
    elif filter_type == "paused":
        stmt = stmt.where(Order.status == "paused")
    elif filter_type == "abnormal":
        stmt = stmt.where(Order.status == "rejected")
    elif filter_type == "today_completed":
        stmt = stmt.where(and_(Order.status == "completed", func.date(Order.updated_at) == func.current_date()))
    elif filter_type == "week_completed":
        stmt = stmt.where(and_(Order.status == "completed", week_cond(Order.updated_at)))
    elif filter_type == "month_completed":
        stmt = stmt.where(and_(Order.status == "completed", month_cond(Order.updated_at)))
    elif filter_type == "month_new":
        stmt = stmt.where(month_new_condition())
    elif filter_type == "delivery_risk":
        stmt = stmt.where(delivery_risk_condition())
    elif filter_type == "stage_overdue":
        stmt = stmt.where(stage_overdue_condition())
    stmt = _apply_user_filter(stmt, user)
    if my_nodes_only:
        stmt = stmt.where(Order.created_by != user.id)
    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0
    result = await db.execute(
        stmt.order_by(Order.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    orders = []
    for order, creator_name in result.all():
        order.creator_name = creator_name
        orders.append(order)
    handler_names = await _current_handler_names(db, orders)
    for order in orders:
        order.current_handler_name = handler_names.get(order.current_stage_code)

    return orders, total


async def _current_handler_names(
    db: AsyncSession, orders: list[Order]
) -> dict[str, str]:
    """Resolve active assignees for each order's current node."""
    stage_codes = {order.current_stage_code for order in orders if order.current_stage_code}
    if not stage_codes:
        return {}
    result = await db.execute(
        select(WorkflowStageRule.stage_code, User.display_name)
        .select_from(WorkflowStageRuleAssignee)
        .join(WorkflowStageRule, WorkflowStageRule.id == WorkflowStageRuleAssignee.stage_rule_id)
        .join(User, User.id == WorkflowStageRuleAssignee.user_id)
        .where(
            WorkflowStageRule.enabled.is_(True),
            WorkflowStageRule.stage_code.in_(stage_codes),
            User.is_active.is_(True),
        )
        .order_by(User.display_name, User.id)
    )
    names: dict[str, list[str]] = {}
    for stage_code, display_name in result.all():
        names.setdefault(stage_code, []).append(display_name)
    return {key: "、".join(values) for key, values in names.items()}


async def get_current_handler_name(db: AsyncSession, order: Order) -> Optional[str]:
    """Return the configured active handler name(s) for an order's current stage."""
    return (await _current_handler_names(db, [order])).get(order.current_stage_code)


async def list_order_filter_options(db: AsyncSession) -> list[dict[str, int | str]]:
    """Return active handlers configured on current node rules."""
    result = await db.execute(
        select(User.id, User.display_name)
        .select_from(WorkflowStageRuleAssignee)
        .join(WorkflowStageRule, WorkflowStageRule.id == WorkflowStageRuleAssignee.stage_rule_id)
        .join(User, User.id == WorkflowStageRuleAssignee.user_id)
        .where(
            WorkflowStageRule.enabled.is_(True),
            User.is_active.is_(True),
        )
        .distinct()
        .order_by(User.display_name, User.id)
    )
    return [{"id": user_id, "name": display_name} for user_id, display_name in result.all()]

async def get_order_history(
    db: AsyncSession, order_id: int
):
    """Return the full transition history for an order, with operator names."""
    from app.auth.models import User
    result = await db.execute(
        select(OrderHistory, User.display_name.label("operator_name"))
        .outerjoin(User, OrderHistory.operator_id == User.id)
        .where(OrderHistory.order_id == order_id)
        .order_by(OrderHistory.created_at.asc())
    )
    rows = result.all()
    histories = []
    for h, op_name in rows:
        d = {
            "id": h.id, "order_id": h.order_id,
            "from_node": h.from_node, "to_node": h.to_node,
            "from_stage_code": h.from_stage_code, "to_stage_code": h.to_stage_code,
            "action": h.action, "operator_id": h.operator_id,
            "operator_name": op_name,
            "comment": h.comment, "created_at": h.created_at,
        }
        histories.append(d)
    return histories


_HISTORY_VIEW_ERP_STAGES = frozenset({
    "erp_order_submitted",
    "erp_order_reviewed",
    "pmc_calculation_complete",
    "plan_order_approved",
    "material_kitting_confirmed",
    "pmc_production_plan_released",
})


def _history_view_content_type(stage) -> str:
    if stage.code == "product_manufacturing":
        return "mes"
    if stage.code in _HISTORY_VIEW_ERP_STAGES or stage.status_source == "erp":
        return "erp"
    if stage.allows_material_files:
        return "inquiry_files"
    return "history"


async def get_order_history_view(
    db: AsyncSession,
    order_id: int,
    stage_code: str,
    user: User,
) -> dict:
    """Build a read-only, stage-scoped historical projection."""
    order = await get_order(db, order_id)
    if order is None or not await _can_view_order(db, order, user):
        raise LookupError("订单不存在")
    stage = get_stage(stage_code)
    if stage is None:
        raise LookupError("节点不存在")

    history = await get_order_history(db, order_id)
    visited_codes = {
        code
        for item in history
        for code in (item.get("from_stage_code"), item.get("to_stage_code"))
        if code
    }
    current_index = next(
        (index for index, candidate in enumerate(STAGES) if candidate.code == order.current_stage_code),
        -1,
    )
    stage_index = next(
        (index for index, candidate in enumerate(STAGES) if candidate.code == stage.code),
        -1,
    )
    if stage.code != order.current_stage_code and stage.code not in visited_codes and stage_index > current_index:
        raise LookupError("节点尚未到达")
    if stage.code == order.current_stage_code:
        state = "current"
    elif any(
        item.get("action") == "stage_skip" and item.get("from_stage_code") == stage.code
        for item in history
    ):
        state = "skipped"
    else:
        state = "done"

    stage_context_events = [
        item for item in history
        if item.get("from_stage_code") == stage.code or item.get("to_stage_code") == stage.code
    ]
    departures = [
        item for item in stage_context_events
        if item.get("from_stage_code") == stage.code and item.get("to_stage_code") != stage.code
    ]
    # A node history is a concise record of the node leaving flow only.  Do
    # not mix the preceding arrival or intermediate status updates into it.
    stage_events = departures[-1:]
    entered_at = next(
        (item.get("created_at") for item in stage_context_events if item.get("to_stage_code") == stage.code),
        None,
    )
    completed_at = stage_events[0].get("created_at") if stage_events else None

    content_type = _history_view_content_type(stage)
    files = []
    # Inquiry evidence belongs to the exact node that saved it.  Do not
    # project those files into ERP, MES, or unfinished-node history views.
    if content_type == "inquiry_files" and state == "done":
        rows = (await db.execute(
            select(InquiryFile, InquiryFileVersion)
            .join(InquiryFileVersion, InquiryFileVersion.file_id == InquiryFile.id)
            .where(
                InquiryFile.order_id == order_id,
                InquiryFile.deleted_at.is_(None),
            )
            .order_by(InquiryFile.id, InquiryFileVersion.version_no.desc())
        )).all()
        seen_file_ids: set[int] = set()
        for attachment, version in rows:
            if attachment.id in seen_file_ids:
                continue
            seen_file_ids.add(attachment.id)
            files.append({
                "id": attachment.id,
                "stage_code": version.stage_code,
                "stage_name": _history_stage_label(version.stage_code),
                "original_name": attachment.original_name,
                "relative_path": version.relative_path,
                "current_version": version.version_no,
                "version_id": version.id,
                "size_bytes": version.size_bytes,
                "can_download": True,
                "is_excel": attachment.original_name.lower().endswith((".xls", ".xlsx")),
            })

        legacy_rows = (await db.execute(
            select(InquiryFile, InquiryFileEvent)
            .join(InquiryFileEvent, InquiryFileEvent.file_id == InquiryFile.id)
            .where(
                InquiryFile.order_id == order_id,
                InquiryFile.deleted_at.is_(None),
                InquiryFileEvent.event_type.in_(("uploaded", "file_saved")),
                ~exists(select(InquiryFileVersion.id).where(InquiryFileVersion.file_id == InquiryFile.id)),
            )
            .order_by(InquiryFile.id, InquiryFileEvent.id.desc())
        )).all()
        for attachment, _event in legacy_rows:
            if attachment.id in seen_file_ids:
                continue
            seen_file_ids.add(attachment.id)
            files.append({
                "id": attachment.id,
                "stage_code": _event.stage_code,
                "stage_name": _history_stage_label(_event.stage_code),
                "original_name": attachment.original_name,
                "relative_path": attachment.current_path or attachment.original_name,
                "current_version": 0,
                "version_id": None,
                "size_bytes": attachment.size_bytes,
                "can_download": True,
                "is_excel": attachment.original_name.lower().endswith((".xls", ".xlsx")),
            })

    return {
        "content_type": content_type,
        "stage": {
            "code": stage.code,
            "label": stage.label,
            "state": state,
            "entered_at": entered_at,
            "completed_at": completed_at,
        },
        "history": stage_events,
        "files": files,
    }