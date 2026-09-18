"""Order business logic with user-isolation filtering."""
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, text, update as sa_update
from sqlalchemy.orm import selectinload
from app.orders.models import InquiryEditorSession, Order, OrderHistory, Approval, InquiryFile
from app.orders.filters import week_cond, month_cond
from app.auth.models import User, NodeTransition
from app.workflow.level_models import (
    NodeApprovalLevel, LevelApprover, OrderCurrentLevel, LevelApprovalRecord, OrderStageAssignee,
)
from app.workflow.config_service import get_order_stage_rule, get_published_version
from app.workflow.inquiry_stages import get_stage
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


async def change_order_lifecycle(
    db: AsyncSession, order: Order, user: User, action: str, comment: str = ""
) -> Order:
    """Pause, resume, terminate, or restore an order with an auditable action."""
    action = (action or "").strip()
    is_admin = user.role == "admin"
    is_initiator = order.created_by == user.id
    if not (is_admin or is_initiator):
        raise PermissionError("仅发起人或管理员可以操作订单生命周期")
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
        workflow_version_id=order.workflow_version_id,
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
        workflow_version_id=order.workflow_version_id,
        current_stage_code=stage_code,
    )
    try:
        return await get_order_stage_rule(db, lookup_order)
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
    if rule.file_policy == "edit":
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
    db.add(OrderHistory(
        order_id=order.id,
        from_node=stage.parent_node_id,
        to_node=next_stage.parent_node_id,
        from_stage_code=stage.code,
        to_stage_code=next_stage.code,
        workflow_version_id=order.workflow_version_id,
        action=f"stage_{action_name}",
        operator_id=user.id,
        comment=f"{stage.label} -> {next_stage.label}",
    ))
    if rule.file_policy in {"view", "upload", "edit"} and next_rule.file_policy == "none":
        await inquiry_files.archive_inquiry_folder(db, order, user)
    await db.flush()
    return order


async def reject_inquiry_stage(
    db: AsyncSession, order: Order, user: User, comment: str, target_stage_code: str | None = None
) -> Order:
    """Reject to an administrator-configured target in this order's version."""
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
        workflow_version_id=order.workflow_version_id,
        action="stage_reject",
        operator_id=user.id,
        comment=comment,
    ))
    await db.flush()
    return order


def can_delete_inquiry_file(file: InquiryFile, user: User) -> bool:
    return file.deleted_at is None and file.uploaded_by == user.id


async def create_inquiry(
    db: AsyncSession, inquiry_no: str, customer_name: str, uploads: list, user: User
) -> Order:
    """Create an inquiry and place it at the first material update stage."""
    if not user.can_create_orders:
        raise ValueError("没有询案发起权限")
    inquiry_no = (inquiry_no or "").strip()
    customer_name = (customer_name or "").strip()
    if not inquiry_no:
        raise ValueError("询案号不能为空")
    if not customer_name:
        raise ValueError("客户名称不能为空")
    if not uploads:
        raise ValueError("至少上传一个附件")
    if await db.scalar(select(Order.id).where(Order.inquiry_no == inquiry_no).limit(1)):
        raise ValueError("询案号已存在")
    published_version = await get_published_version(db)
    order = Order(
        order_no=_generate_order_no(),
        inquiry_no=inquiry_no,
        customer_name=customer_name,
        current_node_id=1,
        current_stage_code="inquiry_start",
        workflow_version_id=published_version.id,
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
    db.add(OrderHistory(
        order_id=order.id,
        from_node=0,
        to_node=1,
        from_stage_code="inquiry_start",
        to_stage_code="inquiry_start",
        workflow_version_id=order.workflow_version_id,
        action="submit",
        operator_id=user.id,
        comment="询案发起",
    ))
    await db.flush()
    return order


async def can_edit_inquiry_files(db: AsyncSession, order: Order, user: User) -> bool:
    if order.status not in ("pending", "in_progress"):
        return False
    try:
        rule = await _get_current_runtime_rule(db, order)
    except ValueError:
        return False
    return rule.enabled and rule.file_policy == "edit" and await _is_runtime_rule_assignee(rule, user)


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


def is_approval_stage(order: Order) -> bool:
    """Whether an order is currently at an approval stage.

    Older orders predate ``current_stage_code`` and retain their original
    node-based approval behavior. Inquiry orders must explicitly be at an
    approval stage before an approval level can be acted on.
    """
    if order.current_stage_code is None:
        return True
    stage = get_stage(order.current_stage_code)
    return bool(stage and stage.is_approval)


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


# ── Multi-level approval helpers ────────────────────────────────────────────

async def _get_first_level_of_node(db: AsyncSession, node_id: int) -> Optional[NodeApprovalLevel]:
    """Return the LATEST active version of level_order=1 for the given node, or None.

    Versioning: the (node_id, level_order, version) triplet is unique; the
    "active" version for new orders is the max(version) row with is_active=1.
    Soft-deleted rows (is_active=0) are skipped.
    """
    r = await db.execute(
        select(NodeApprovalLevel)
        .where(
            NodeApprovalLevel.node_id == node_id,
            NodeApprovalLevel.level_order == 1,
            NodeApprovalLevel.is_active == 1,
        )
        .order_by(NodeApprovalLevel.version.desc())
        .limit(1)
    )
    return r.scalar_one_or_none()


async def _get_next_level(
    db: AsyncSession, current: NodeApprovalLevel, target_version: int
) -> Optional[NodeApprovalLevel]:
    """Return the next level in the same node at the given publish version, or None.

    Phase 6 (node-level versioning): the order is bound to a specific node
    publish version. When the order moves on, it must look up the next level
    at THAT version, not the latest active. Returns None if no next level
    exists at the target version (e.g. the next level was added in a later
    publish) — the caller should then treat the node as fully completed.
    """
    r = await db.execute(
        select(NodeApprovalLevel)
        .where(
            NodeApprovalLevel.node_id == current.node_id,
            NodeApprovalLevel.level_order == current.level_order + 1,
            NodeApprovalLevel.version == target_version,
        )
        .limit(1)
    )
    return r.scalar_one_or_none()


async def _get_prev_level(
    db: AsyncSession, current: NodeApprovalLevel, target_version: int
) -> Optional[NodeApprovalLevel]:
    """Return the previous level in the same node at the given publish version, or None.

    Phase 6: same as _get_next_level — versioned lookup so in-flight orders
    follow the snapshot they entered with.
    """
    r = await db.execute(
        select(NodeApprovalLevel)
        .where(
            NodeApprovalLevel.node_id == current.node_id,
            NodeApprovalLevel.level_order == current.level_order - 1,
            NodeApprovalLevel.version == target_version,
        )
        .limit(1)
    )
    return r.scalar_one_or_none()


async def _user_is_level_approver(
    db: AsyncSession, user_id: int, level_id: int, level_version: int
) -> bool:
    """Return True if user is bound to the given level at the given version.

    Version-scoped: matches (level_id, user_id, version=level_version).
    For admin users, caller should bypass this check.
    """
    r = await db.scalar(
        select(LevelApprover.id)
        .where(
            LevelApprover.level_id == level_id,
            LevelApprover.user_id == user_id,
            LevelApprover.version == level_version,
        )
    )
    return r is not None


async def _has_user_acted_in_current_level_round(
    db: AsyncSession, order_id: int, ocl: OrderCurrentLevel, user_id: int,
) -> bool:
    """Return whether the user already acted in this level's current round.

    Historical audit records must remain available when an order returns to a
    node.  A cross-node entry or a same-node rejection starts a new round, so
    only records at or after that boundary can block another action.
    """
    round_started_at = await db.scalar(
        select(OrderHistory.created_at)
        .where(
            OrderHistory.order_id == order_id,
            or_(
                and_(
                    OrderHistory.to_node == ocl.node_id,
                    or_(
                        OrderHistory.action == "submit",
                        OrderHistory.from_node != ocl.node_id,
                    ),
                ),
                and_(
                    OrderHistory.action == "reject",
                    OrderHistory.from_node == ocl.node_id,
                    OrderHistory.to_node == ocl.node_id,
                ),
            ),
        )
        .order_by(OrderHistory.created_at.desc(), OrderHistory.id.desc())
        .limit(1)
    )
    acted = select(LevelApprovalRecord.id).where(
        LevelApprovalRecord.order_id == order_id,
        LevelApprovalRecord.level_id == ocl.current_level_id,
        LevelApprovalRecord.user_id == user_id,
    )
    if round_started_at is not None:
        acted = acted.where(LevelApprovalRecord.created_at >= round_started_at)
    return await db.scalar(acted.limit(1)) is not None


async def _eligible_level_approver_count(
    db: AsyncSession, level: NodeApprovalLevel, creator_id: int
) -> int:
    """Count active approvers for a level, excluding the order creator."""
    count = await db.scalar(
        select(func.count(func.distinct(LevelApprover.user_id)))
        .join(User, User.id == LevelApprover.user_id)
        .where(
            LevelApprover.level_id == level.id,
            LevelApprover.version == level.version,
            LevelApprover.user_id != creator_id,
            User.role.in_(("approver", "viewer")),
            User.is_active == 1,
            User.wecom_status == 1,
        )
    )
    return int(count or 0)


async def _activate_order_level(db: AsyncSession, order: Order, level: NodeApprovalLevel):
    """Create or replace order_current_levels row pointing to `level`.

    Snapshots the level's version into level_version so approval matching
    keeps honoring the config the order entered with.
    """
    existing = await db.get(OrderCurrentLevel, order.id)
    if existing:
        existing.current_level_id = level.id
        existing.node_id = level.node_id
        existing.level_version = level.version
        existing.level_status = "in_progress"
        existing.approved_count = 0
        existing.reject_target = None
        existing.original_level_id = None
        existing.original_node_id = None
    else:
        db.add(OrderCurrentLevel(
            order_id=order.id,
            node_id=level.node_id,
            current_level_id=level.id,
            level_version=level.version,
            level_status="in_progress",
            approved_count=0,
        ))


async def _get_user_approver_node_ids(db: AsyncSession, user_id: int) -> list[int]:
    """Return node IDs the user can approve, derived from level_approvers.

    Replaces the legacy _get_approver_node_ids() which read the dropped
    node_approvers table. A user "approves node N" if they appear in any
    active-level binding for N.
    """
    r = await db.execute(
        select(NodeApprovalLevel.node_id)
        .join(LevelApprover, LevelApprover.level_id == NodeApprovalLevel.id)
        .where(
            LevelApprover.user_id == user_id,
            NodeApprovalLevel.is_active == 1,
        )
        .distinct()
    )
    return sorted({row[0] for row in r.all()})


def _apply_user_filter(stmt, user: User, approver_node_ids: list[int]):
    """Mutate a select() statement to apply role-based filtering.

    - admin:     no filter (see all orders)
    - viewer:    no filter (see all orders, read-only enforced at route level)
    - approver:  only orders at nodes they can approve, or orders they"ve
                  previously approved.
    """
    if user.role == "admin":
        return stmt
    if user.role == "viewer":
        return stmt  # read-only enforced at route level
    # approver: current_node is one they approve OR they approved before
    return stmt.where(
        or_(
            Order.current_node_id.in_(approver_node_ids),
            Order.id.in_(
                select(Approval.order_id).where(
                    Approval.approver_id == user.id
                )
            ),
        )
    )


# 鈹€鈹€ CRUD operations 鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€

async def create_order(
    db: AsyncSession, data: dict, user: User
) -> Order:
    """Create a new order and start the workflow."""
    if not user.can_create_orders:
        raise ValueError("没有订单录入权限")

    first_level = await _get_first_level_of_node(db, 1)
    if first_level is None:
        raise ValueError("客户下单尚未配置")
    eligible_count = await _eligible_level_approver_count(db, first_level, user.id)
    if eligible_count < first_level.required_count:
        raise ValueError("客户下单必须配置足够的其他审批人")

    order = Order(
        order_no=_generate_order_no(),
        customer_name=data["customer_name"],
        product_desc=data.get("product_desc"),
        amount=data.get("amount", 0.0),
        delivery_date=data.get("delivery_date"),
        current_node_id=1,
        status="pending",
        created_by=user.id,
    )
    db.add(order)
    await db.flush()

    # Record creation in order_history
    history = OrderHistory(
        order_id=order.id,
        from_node=0,
        to_node=1,
        action="submit",
        operator_id=user.id,
        comment="订单创建",
    )
    db.add(history)

    # Initialize multi-level approval state with the validated initial review.
    await _activate_order_level(db, order, first_level)

    # Refresh so server-default columns (created_at, updated_at) are loaded
    # for Pydantic serialization after the session commits.
    await db.refresh(order)
    return order

async def reconcile_orphan_orders_for_node(db: AsyncSession, node_id: int) -> int:
    """Attach the latest level snapshot to pending orders that have none."""
    first_level = await _get_first_level_of_node(db, node_id)
    if first_level is None:
        return 0

    result = await db.execute(
        select(Order)
        .where(
            Order.current_node_id == node_id,
            Order.status == "pending",
            ~Order.id.in_(select(OrderCurrentLevel.order_id)),
        )
        .order_by(Order.id)
    )
    initialized = 0
    for order in result.scalars().all():
        if not is_approval_stage(order):
            continue
        eligible_count = await _eligible_level_approver_count(
            db, first_level, order.created_by
        )
        if eligible_count < first_level.required_count:
            continue
        await _activate_order_level(db, order, first_level)
        initialized += 1

    await db.flush()
    return initialized


async def clear_stale_inquiry_material_approval_levels(db: AsyncSession) -> int:
    """Remove approval-level rows left on inquiry material stages.

    Material stages share their parent approval node id, so older repair logic
    could create an ``OrderCurrentLevel`` row before the material chain had
    reached its actual approval stage.
    """
    result = await db.execute(
        select(Order, OrderCurrentLevel)
        .join(OrderCurrentLevel, OrderCurrentLevel.order_id == Order.id)
        .where(Order.current_stage_code.is_not(None))
    )
    removed = 0
    for order, current_level in result.all():
        stage = get_stage(order.current_stage_code)
        if stage is not None and not stage.is_approval:
            await db.delete(current_level)
            removed += 1
    await db.flush()
    return removed


async def backfill_approval_history(db: AsyncSession) -> int:
    """Create legacy history rows for completed multi-level approvals once."""
    level_result = await db.execute(
        select(LevelApprovalRecord, NodeApprovalLevel.node_id)
        .join(NodeApprovalLevel, NodeApprovalLevel.id == LevelApprovalRecord.level_id)
    )
    approval_result = await db.execute(select(Approval))
    existing = {
        (a.order_id, a.node_id, a.approver_id, a.action, a.comment, a.created_at)
        for a in approval_result.scalars().all()
    }
    missing_records = [
        (record, node_id)
        for record, node_id in level_result.all()
        if (record.order_id, node_id, record.user_id, record.action, record.comment, record.created_at)
        not in existing
    ]
    for record, node_id in missing_records:
        db.add(Approval(
            order_id=record.order_id,
            node_id=node_id,
            approver_id=record.user_id,
            action=record.action,
            comment=record.comment,
            created_at=record.created_at,
        ))
    await db.flush()
    return len(missing_records)
async def reconcile_all_orphan_orders(db: AsyncSession) -> dict[int, int]:
    """Repair every workflow node without modifying existing snapshots."""
    repaired: dict[int, int] = {}
    for node_id in sorted(NODES):
        count = await reconcile_orphan_orders_for_node(db, node_id)
        if count:
            repaired[node_id] = count
    return repaired



async def get_entry_history(
    db: AsyncSession,
    user: User,
    page: int = 1,
    page_size: int = 20,
    search: Optional[str] = None,
    status_filter: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
) -> tuple[list[dict], int]:
    """Return entry history within the user's allowed scope.

    Viewers can inspect all entry records. Other non-admin users can inspect
    only orders they created. Administrators are deliberately excluded from
    this endpoint by policy, even though they can inspect orders elsewhere.
    """
    if user.role == "admin":
        return [], 0

    stmt = (
        select(Order, User.display_name.label("creator_name"))
        .outerjoin(User, Order.created_by == User.id)
    )
    if user.role != "viewer":
        stmt = stmt.where(Order.created_by == user.id)
    if search:
        stmt = stmt.where(
            or_(
                Order.inquiry_no.ilike(f"%{search}%"),
                Order.customer_name.ilike(f"%{search}%"),
            )
        )
    if status_filter:
        stmt = stmt.where(Order.status == status_filter)
    if start_date:
        stmt = stmt.where(Order.created_at >= start_date)
    if end_date:
        stmt = stmt.where(Order.created_at < end_date)

    total = int((await db.execute(
        select(func.count()).select_from(stmt.subquery())
    )).scalar() or 0)
    result = await db.execute(
        stmt.order_by(Order.created_at.desc(), Order.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = []
    for order, creator_name in result.all():
        item = {
            "id": order.id,
            "inquiry_no": order.inquiry_no,
            "customer_name": order.customer_name,
            "product_desc": order.product_desc,
            "amount": order.amount or 0,
            "delivery_date": order.delivery_date,
            "current_node_id": order.current_node_id,
            "status": order.status,
            "version": order.version,
            "created_by": order.created_by,
            "created_at": order.created_at,
            "updated_at": order.updated_at,
            "creator_name": creator_name,
        }
        items.append(item)
    return items, total


async def get_my_approval_history(
    db: AsyncSession,
    user: User,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict], int]:
    """Return the current user's approval actions with node-level details."""
    result = await db.execute(
        select(LevelApprovalRecord, NodeApprovalLevel, Order, User.display_name)
        .join(NodeApprovalLevel, NodeApprovalLevel.id == LevelApprovalRecord.level_id)
        .join(Order, Order.id == LevelApprovalRecord.order_id)
        .join(User, User.id == LevelApprovalRecord.user_id)
        .where(LevelApprovalRecord.user_id == user.id)
    )
    records = []
    level_keys = set()
    for record, level, order, approver_name in result.all():
        key = (order.id, record.user_id, record.action, record.comment, level.node_id)
        level_keys.add(key)
        records.append({
            "id": record.id,
            "order_id": order.id,
            "project_no": order.project_no,
            "inquiry_no": order.inquiry_no,
            "customer_name": order.customer_name,
            "amount": order.amount or 0,
            "node_id": level.node_id,
            "node_name": NODES.get(level.node_id, {}).get("label", f"节点{level.node_id}"),
            "level_order": level.level_order,
            "level_name": level.name or f"级别{level.level_order}",
            "approver_name": approver_name,
            "action": record.action,
            "comment": record.comment,
            "created_at": record.created_at,
        })

    legacy_result = await db.execute(
        select(Approval, Order, User.display_name)
        .join(Order, Order.id == Approval.order_id)
        .join(User, User.id == Approval.approver_id)
        .where(Approval.approver_id == user.id)
    )
    for approval, order, approver_name in legacy_result.all():
        key = (order.id, approval.approver_id, approval.action, approval.comment, approval.node_id)
        if key in level_keys:
            continue
        records.append({
            "id": approval.id,
            "order_id": order.id,
            "project_no": order.project_no,
            "inquiry_no": order.inquiry_no,
            "customer_name": order.customer_name,
            "amount": order.amount or 0,
            "node_id": approval.node_id,
            "node_name": NODES.get(approval.node_id, {}).get("label", f"节点{approval.node_id}"),
            "level_order": None,
            "level_name": None,
            "approver_name": approver_name,
            "action": approval.action,
            "comment": approval.comment,
            "created_at": approval.created_at,
        })

    records.sort(
        key=lambda item: item["created_at"] or datetime.min,
        reverse=True,
    )
    total = len(records)
    start = (page - 1) * page_size
    return records[start:start + page_size], total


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

async def get_order(db: AsyncSession, order_id: int) -> Optional[Order]:
    """Get a single order by ID."""
    result = await db.execute(select(Order).where(Order.id == order_id))
    return result.scalar_one_or_none()


async def get_my_tasks(db: AsyncSession, user: User) -> list[dict]:
    """Return the user's current approval and material-handling tasks."""
    if user.role not in ("approver", "viewer"):
        return []

    material_result = await db.execute(
        select(Order, OrderStageAssignee)
        .join(
            OrderStageAssignee,
            and_(
                OrderStageAssignee.stage_code == Order.current_stage_code,
                OrderStageAssignee.user_id == user.id,
            ),
        )
        .where(Order.status == "pending")
    )
    tasks: list[dict] = []
    seen_order_ids: set[int] = set()
    for order, _ in material_result.all():
        stage = get_stage(order.current_stage_code)
        if stage is None or stage.is_approval:
            continue
        seen_order_ids.add(order.id)
        tasks.append({
            "id": f"material-{order.id}-{stage.code}",
            "task_type": "material",
            "order_id": order.id,
            "inquiry_no": order.inquiry_no,
            "customer_name": order.customer_name,
            "current_node_id": order.current_node_id,
            "stage_code": stage.code,
            "stage_name": stage.label,
            "arrived_at": order.updated_at or order.created_at,
            "project_no_required": stage.project_no_required,
        })

    approval_result = await db.execute(
        select(Order, NodeApprovalLevel)
        .join(OrderCurrentLevel, OrderCurrentLevel.order_id == Order.id)
        .join(NodeApprovalLevel, NodeApprovalLevel.id == OrderCurrentLevel.current_level_id)
        .join(
            LevelApprover,
            and_(
                LevelApprover.level_id == OrderCurrentLevel.current_level_id,
                LevelApprover.version == OrderCurrentLevel.level_version,
                LevelApprover.user_id == user.id,
            ),
        )
        .where(
            Order.status == "pending",
            OrderCurrentLevel.level_status == "in_progress",
            Order.created_by != user.id,
        )
    )
    for order, level in approval_result.all():
        if order.id in seen_order_ids:
            continue
        if not is_approval_stage(order):
            continue
        stage = get_stage(order.current_stage_code)
        tasks.append({
            "id": f"approval-{order.id}-{level.id}",
            "task_type": "approval",
            "order_id": order.id,
            "inquiry_no": order.inquiry_no,
            "customer_name": order.customer_name,
            "current_node_id": order.current_node_id,
            "stage_code": order.current_stage_code,
            "stage_name": stage.label if stage else NODES.get(order.current_node_id, {}).get("label", f"节点{order.current_node_id}"),
            "arrived_at": order.updated_at or order.created_at,
            "project_no_required": False,
        })
    return sorted(tasks, key=lambda item: item["arrived_at"] or datetime.min)


async def list_orders(
    db: AsyncSession,
    user: User,
    approver_node_ids: list[int],
    page: int = 1,
    page_size: int = 20,
    status_filter: Optional[str] = None,
    node_filter: Optional[int] = None,
    search: Optional[str] = None,
    filter_type: Optional[str] = None,
    my_approvals: bool = False,
    my_nodes_only: bool = False,
) -> tuple[list[Order], int]:
    """List orders with role-based filtering and pagination."""
    stmt = select(Order)

    if status_filter:
        stmt = stmt.where(Order.status == status_filter)
    if node_filter:
        stmt = stmt.where(Order.current_node_id == node_filter)
    if search:
        stmt = stmt.where(
            or_(
                Order.inquiry_no.ilike(f"%{search}%"),
                Order.customer_name.ilike(f"%{search}%"),
            )
        )
    if filter_type == "pending_approval":
        stmt = stmt.where(Order.status == "pending")
    elif filter_type == "today_new":
        stmt = stmt.where(func.date(Order.created_at) == func.current_date())
    elif filter_type == "in_progress":
        stmt = stmt.where(Order.status.in_(("pending", "approved", "in_progress")))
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

    # Apply scope filter
    if my_nodes_only:
        if user.role not in ("approver", "viewer"):
            stmt = stmt.where(False)
        else:
            actionable_orders = (
                select(OrderCurrentLevel.order_id)
                .join(
                    LevelApprover,
                    and_(
                        LevelApprover.level_id == OrderCurrentLevel.current_level_id,
                        LevelApprover.version == OrderCurrentLevel.level_version,
                    ),
                )
                .where(
                    OrderCurrentLevel.level_status == "in_progress",
                    LevelApprover.user_id == user.id,
                )
            )
            stmt = stmt.where(
                Order.id.in_(actionable_orders),
                Order.created_by != user.id,
            )
    elif my_approvals:
        stmt = stmt.where(
            Order.id.in_(
                select(Approval.order_id).where(Approval.approver_id == user.id)
            )
        )
    else:
        stmt = _apply_user_filter(stmt, user, approver_node_ids)

    # Count
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await db.execute(count_stmt)).scalar() or 0

    # Paginate
    stmt = stmt.order_by(Order.created_at.desc())
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(stmt)
    items = list(result.scalars().all())

    # Attach latest approval data per order for my_approvals mode
    if my_approvals and items:
        order_ids = [o.id for o in items]
        subq = (
            select(
                Approval.order_id,
                func.max(Approval.id).label("max_id")
            )
            .where(
                and_(
                    Approval.order_id.in_(order_ids),
                    Approval.approver_id == user.id
                )
            )
            .group_by(Approval.order_id)
        ).subquery()
        result2 = await db.execute(
            select(Approval).join(subq, Approval.id == subq.c.max_id)
        )
        approval_map = {a.order_id: a for a in result2.scalars().all()}
        for order in items:
            a = approval_map.get(order.id)
            if a:
                order.approval_node_id = a.node_id
                order.approval_action = a.action
                order.approval_at = a.created_at

    return items, total


# 鈹€鈹€ Approval logic 鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€

async def can_approve(
    db: AsyncSession, user: User, order: Order
) -> bool:
    """Check if user can approve this order at its current node + level.

    Multi-level system only. Administrators never approve; approvers and
    viewers may approve only when bound to the current level/version.
    """
    if not is_approval_stage(order):
        return False
    if user.role not in ("approver", "viewer"):
        return False
    if order.created_by == user.id:
        return False

    ocl = await db.get(OrderCurrentLevel, order.id)
    if ocl and ocl.level_status == "in_progress":
        is_level_approver = await _user_is_level_approver(
            db, user.id, ocl.current_level_id, ocl.level_version
        )
        return is_level_approver and not await _has_user_acted_in_current_level_round(
            db, order.id, ocl, user.id
        )
    # No active OCL → order is in a non-approvable state (orphan).
    # Returning False prevents the API from accepting the click.
    return False


async def approve_order(
    db: AsyncSession,
    order: Order,
    user: User,
    action: str,
    target_node_id: Optional[int] = None,
    comment: Optional[str] = None,
) -> Order:
    """Approve or reject an order, conditionally routing to a target node."""
    # Validate target node
    allowed = await _get_allowed_transitions(db, order.current_node_id)
    if action == "approve" and target_node_id is not None:
        if target_node_id not in allowed and target_node_id != 0:
            raise ValueError(f"不允许从节点 {order.current_node_id} 跳转到节点 {target_node_id}")

    # Optimistic lock: increment version
    result = await db.execute(
        select(Order).where(
            and_(Order.id == order.id, Order.version == order.version)
        )
    )
    current = result.scalar_one_or_none()
    if current is None:
        raise ValueError("订单已被他人处理，请刷新页面")

    # Save old node before modification (identity map shares the same object)
    old_node_id = order.current_node_id

    # Update order state
    if target_node_id == 0:
        current.status = "rejected"
    elif action == "reject":
        new_target = max(old_node_id - 1, 1)
        if new_target == old_node_id:
            current.status = "rejected"
        else:
            current.status = "pending"
            current.current_node_id = new_target
            target_node_id = new_target
    else:
        is_final = len(allowed) == 0 or old_node_id == max(NODES.keys())
        if is_final:
            current.status = "completed"
        else:
            target_node_id = target_node_id if target_node_id is not None else allowed[0]
            current.status = "pending"
            current.current_node_id = target_node_id
            _record_skipped_nodes(
                db, order.id, old_node_id, target_node_id, user.id
            )
        current.current_node_id = 0 if is_final else current.current_node_id
    current.version += 1

    # Record approval
    approval = Approval(
        order_id=order.id,
        node_id=old_node_id,
        approver_id=user.id,
        action=action,
        comment=comment,
    )
    db.add(approval)

    # Record transition history
    target_node = target_node_id if action in ("approve", "reject") else None
    history = OrderHistory(
        order_id=order.id,
        from_node=old_node_id,
        to_node=target_node,
        action=action,
        operator_id=user.id,
        comment=comment,
    )
    db.add(history)

    # Outbox: enqueue notification for the next node's active-level approvers.
    # Looks up level_approvers bound to ALL active levels of the target node,
    # not just L1 — so the notification reaches whoever can currently approve.
    if action == "approve" and target_node_id and target_node_id > 0:
        result = await db.execute(
            text(
                "SELECT DISTINCT u.wecom_userid FROM users u "
                "JOIN level_approvers la ON la.user_id = u.id "
                "JOIN node_approval_levels lvl ON lvl.id = la.level_id "
                "WHERE lvl.node_id = :nid AND lvl.is_active = 1 "
                "AND u.wecom_status = 1"
            ),
            {"nid": target_node_id},
        )
        userids = [row[0] for row in result.all()]
        if userids:
            await notif_outbox.enqueue_approval_notice(db, current, userids)

    return current


# ── Multi-level approval core (Phase 2) ─────────────────────────────────────

async def approve_order_at_level(
    db: AsyncSession,
    order: Order,
    user: User,
    action: str,                            # 'approve' | 'reject'
    target_node_id: Optional[int] = None,   # for cross-node jump on final approve
    reject_target: Optional[str] = None,    # 'current_node_start' | 'prev_level' | 'prev_node'
    comment: Optional[str] = None,
) -> Order:
    """Approve or reject an order within the multi-level system.

    If the order has no order_current_levels row, falls back to the legacy
    approve_order() so older orders still work.
    """
    if not is_approval_stage(order):
        raise ValueError("当前资料节点尚未完成，不能审批")

    ocl = await db.get(OrderCurrentLevel, order.id)
    if ocl is None:
        # Legacy path: order predates the multi-level layer
        return await approve_order(db, order, user, action, target_node_id, comment)

    # Lock the row for concurrent safety
    ocl = await db.scalar(
        select(OrderCurrentLevel)
        .where(OrderCurrentLevel.order_id == order.id)
        .with_for_update()
    )
    if ocl is None or ocl.level_status != "in_progress":
        raise ValueError("该订单当前级别不在审批中")

    current_level = await db.get(NodeApprovalLevel, ocl.current_level_id)
    if current_level is None:
        raise ValueError("级别配置不存在，请联系管理员")

    # Permission check (admin bypasses level_approver binding)
    if user.role != "admin":
        if not await _user_is_level_approver(
            db, user.id, current_level.id, ocl.level_version
        ):
            raise ValueError("您不是当前级别的审批人")
    if await _has_user_acted_in_current_level_round(db, order.id, ocl, user.id):
        raise ValueError("您已完成当前级别审批")

    # Append to level audit log
    db.add(LevelApprovalRecord(
        order_id=order.id,
        level_id=current_level.id,
        user_id=user.id,
        action=action,
        comment=comment,
    ))
    db.add(Approval(
        order_id=order.id,
        node_id=current_level.node_id,
        approver_id=user.id,
        action=action,
        comment=comment,
    ))

    if action == "reject":
        result = await _handle_level_reject(
            db, order, user, current_level, ocl, reject_target, comment
        )
        await db.flush()
        return result

    result = await _handle_level_approve(
        db, order, user, current_level, ocl, target_node_id, comment
    )
    # Ensure all pending mutations (status, current_node_id, version, ocl delete)
    # are flushed to the DB before the route's db.refresh() re-reads the object.
    await db.flush()
    return result


async def _handle_level_approve(
    db: AsyncSession, order: Order, user: User,
    current_level: NodeApprovalLevel, ocl: OrderCurrentLevel,
    target_node_id: Optional[int], comment: Optional[str],
) -> Order:
    """Handle an approve action within a level."""
    ocl.approved_count += 1

    # Parallel level needs more approvals; sequential done after 1
    if ocl.approved_count < current_level.required_count:
        return order

    # Level complete -> move on
    next_level = await _get_next_level(db, current_level, ocl.level_version)
    if next_level is not None:
        # Activate next level within the same node
        await _activate_order_level(db, order, next_level)
        order.version += 1
        db.add(OrderHistory(
            order_id=order.id, from_node=order.current_node_id,
            to_node=order.current_node_id, action="approve",
            operator_id=user.id, comment=f"通过 {current_level.name or f'级别{current_level.level_order}'}",
        ))
        return order

    # All levels of this node complete -> move to next node
    inquiry_stage = get_stage(order.current_stage_code)
    if inquiry_stage is not None and inquiry_stage.is_approval:
        next_stage = get_stage(inquiry_stage.next_code)
        old_node = order.current_node_id
        ocl.level_status = "approved"
        order.version += 1
        if next_stage is None:
            order.status = "completed"
            order.current_node_id = 0
            order.current_stage_code = None
            db.add(OrderHistory(
                order_id=order.id, from_node=old_node, to_node=0,
                from_stage_code=inquiry_stage.code, to_stage_code=None,
                action="approve", operator_id=user.id, comment=comment or "询案流程完成",
            ))
            await db.delete(ocl)
            return order
        order.current_node_id = next_stage.parent_node_id
        order.current_stage_code = next_stage.code
        order.status = "pending"
        db.add(OrderHistory(
            order_id=order.id, from_node=old_node, to_node=next_stage.parent_node_id,
            from_stage_code=inquiry_stage.code, to_stage_code=next_stage.code,
            action="approve", operator_id=user.id,
            comment=comment or f"{inquiry_stage.label} -> {next_stage.label}",
        ))
        await db.delete(ocl)
        if next_stage.is_approval:
            first_of_next = await _get_first_level_of_node(db, next_stage.parent_node_id)
            if first_of_next is None:
                raise ValueError(f"{next_stage.label}尚未配置审批人")
            await _activate_order_level(db, order, first_of_next)
        return order

    allowed = await _get_allowed_transitions(db, order.current_node_id)
    is_final = (len(allowed) == 0) or (order.current_node_id == max(NODES.keys()))
    if is_final:
        # Final approval -> completed
        order.status = "completed"
        order.current_node_id = 0
        ocl.level_status = "approved"
        order.version += 1
        db.add(OrderHistory(
            order_id=order.id, from_node=current_level.node_id,
            to_node=0, action="approve",
            operator_id=user.id, comment=comment or "订单完成",
        ))
        # Remove the order_current_levels row
        await db.delete(ocl)
        return order

    new_node = target_node_id if target_node_id is not None else allowed[0]
    if new_node not in allowed:
        raise ValueError("所选下一节点不在允许的流转范围内")
    old_node = order.current_node_id
    order.current_node_id = new_node
    order.status = "pending"
    order.version += 1
    ocl.level_status = "approved"
    db.add(OrderHistory(
        order_id=order.id, from_node=old_node, to_node=new_node,
        action="approve", operator_id=user.id,
        comment=comment or f"节点{old_node} -> 节点{new_node}",
    ))

    # Activate first level of new node (if any)
    first_of_new = await _get_first_level_of_node(db, new_node)
    if first_of_new:
        await _activate_order_level(db, order, first_of_new)
        _record_skipped_nodes(db, order.id, old_node, new_node, user.id)
    else:
        # No level config for new node: keep the order at the LAST level
        # of the OLD node (the one we just approved) instead of orphaning it
        # with status=pending and no OCL. The operator can re-trigger a
        # re-route once an admin adds the missing level config.
        # Mark the level rejected so it's not silently stuck in_progress.
        ocl.level_status = "rejected"
        order.status = "rejected"
        # Roll back the current_node_id move we already did above.
        order.current_node_id = old_node
        # Adjust history comment so it's clear the move failed.
        last_hist = db.new if False else None  # noqa
        # Update the just-added history entry's to_node back to old_node
        # by appending a correction note via comment override
        # (the history row is still in db.new at this point — flush on return)
        raise ValueError(
            f"目标节点 {new_node} 暂无 active 级别，订单 #{order.id} 暂留 {old_node}，"
            f"请联系管理员配置节点 {new_node} 的审批级别后再推进"
        )

    return order


async def _handle_level_reject(
    db: AsyncSession, order: Order, user: User,
    current_level: NodeApprovalLevel, ocl: OrderCurrentLevel,
    reject_target: Optional[str], comment: Optional[str],
) -> Order:
    """Handle a reject action within a level."""
    target = reject_target or "prev_node"
    ocl.level_status = "rejected"

    if target == "current_node_start":
        first_of_node = await _get_first_level_of_node(db, current_level.node_id)
        if first_of_node and first_of_node.id != current_level.id:
            await _activate_order_level(db, order, first_of_node)
        else:
            # Already at first level -> reject the whole order
            order.status = "rejected"
            ocl.level_status = "rejected"
        new_node_id = current_level.node_id
    elif target == "prev_level":
        prev = await _get_prev_level(db, current_level, ocl.level_version)
        if prev is None:
            raise ValueError("当前级别已是第一级，无法回退到上一级")
        await _activate_order_level(db, order, prev)
        new_node_id = current_level.node_id
    elif target == "prev_node":
        # Find the node that most recently forwarded the order into current_node.
        # Skip same-node level transitions (from_node == to_node).
        prev_node = None
        last_approve = await db.scalar(
            select(OrderHistory.from_node)
            .where(
                OrderHistory.order_id == order.id,
                OrderHistory.action == "approve",
                OrderHistory.to_node == current_level.node_id,
                OrderHistory.from_node != current_level.node_id,
            )
            .order_by(OrderHistory.id.desc())
            .limit(1)
        )
        if last_approve and last_approve > 0:
            prev_node = last_approve
        if prev_node is None or prev_node == current_level.node_id:
            order.status = "rejected"
            new_node_id = current_level.node_id
        else:
            first_of_prev = await _get_first_level_of_node(db, prev_node)
            if first_of_prev is None:
                raise ValueError("上一节点未配置级别")
            order.current_node_id = prev_node
            order.status = "pending"
            await _activate_order_level(db, order, first_of_prev)
            new_node_id = prev_node
    else:
        raise ValueError(f"未知的 reject_target: {target}")

    order.version += 1
    db.add(OrderHistory(
        order_id=order.id, from_node=current_level.node_id, to_node=new_node_id,
        action="reject", operator_id=user.id,
        comment=comment or f"驳回至 {target}",
    ))
    return order


async def get_order_approval_flow(
    db: AsyncSession, order_id: int, include_levels: bool = False
) -> Optional[dict]:
    """Serialize the six-node workflow, optionally including level details."""
    order = await db.get(Order, order_id)
    if order is None:
        return None
    ocl = await db.get(OrderCurrentLevel, order_id)
    current_level_order = None
    if ocl is not None:
        current_level_order = await db.scalar(
            select(NodeApprovalLevel.level_order).where(
                NodeApprovalLevel.id == ocl.current_level_id
            )
        )

    completed_result = await db.execute(
        select(OrderHistory.from_node, OrderHistory.to_node).where(
            OrderHistory.order_id == order_id,
            OrderHistory.action == "approve",
            OrderHistory.from_node.is_not(None),
            OrderHistory.to_node != OrderHistory.from_node,
        )
    )
    completed_nodes = set()
    skipped_nodes = set()
    for from_node, to_node in completed_result.all():
        if from_node:
            completed_nodes.add(from_node)
        if from_node and to_node:
            skipped_nodes.update(_forward_skipped_nodes(from_node, to_node))

    skipped_result = await db.execute(
        select(OrderHistory.from_node).where(
            OrderHistory.order_id == order_id,
            OrderHistory.action == "skip",
            OrderHistory.from_node.is_not(None),
        )
    )
    skipped_nodes.update(row[0] for row in skipped_result.all() if row[0])

    nodes = []
    for node_id in sorted(NODES):
        if ocl is not None and ocl.node_id == node_id:
            publish_version = ocl.level_version
        else:
            publish_version = await db.scalar(
                select(func.max(NodeApprovalLevel.version)).where(
                    NodeApprovalLevel.node_id == node_id,
                    NodeApprovalLevel.is_active == 1,
                )
            )

        levels = []
        if include_levels and publish_version is not None:
            level_result = await db.execute(
                select(NodeApprovalLevel)
                .where(
                    NodeApprovalLevel.node_id == node_id,
                    NodeApprovalLevel.version == publish_version,
                )
                .order_by(NodeApprovalLevel.level_order)
            )
            for level in level_result.scalars().all():
                approver_result = await db.execute(
                    select(User.id, User.display_name)
                    .join(LevelApprover, LevelApprover.user_id == User.id)
                    .where(
                        LevelApprover.level_id == level.id,
                        LevelApprover.version == level.version,
                    )
                    .order_by(User.id)
                )
                record_result = await db.execute(
                    select(LevelApprovalRecord, User.display_name)
                    .join(User, User.id == LevelApprovalRecord.user_id)
                    .where(
                        LevelApprovalRecord.order_id == order_id,
                        LevelApprovalRecord.level_id == level.id,
                    )
                    .order_by(LevelApprovalRecord.created_at, LevelApprovalRecord.id)
                )
                records = [
                    {
                        "id": record.id,
                        "user_id": record.user_id,
                        "user_name": user_name or "",
                        "action": record.action,
                        "comment": record.comment,
                        "created_at": record.created_at,
                    }
                    for record, user_name in record_result.all()
                ]
                level_status = "pending"
                approved_count = sum(1 for record in records if record["action"] == "approve")
                if node_id in completed_nodes:
                    level_status = "completed"
                elif ocl is not None and ocl.current_level_id == level.id:
                    level_status = ocl.level_status
                    approved_count = ocl.approved_count
                elif (
                    ocl is not None
                    and ocl.node_id == node_id
                    and current_level_order is not None
                    and level.level_order < current_level_order
                ):
                    level_status = "completed"
                levels.append({
                    "id": level.id,
                    "level_order": level.level_order,
                    "name": level.name or f"级别{level.level_order}",
                    "approval_mode": level.approval_mode,
                    "required_count": level.required_count,
                    "approved_count": approved_count,
                    "status": level_status,
                    "approvers": [
                        {"id": user_id, "name": name or ""}
                        for user_id, name in approver_result.all()
                    ],
                    "records": records,
                })

        if order.current_node_id == node_id:
            node_status = "rejected" if order.status == "rejected" else "current"
        elif node_id in completed_nodes:
            node_status = "completed"
        elif node_id in skipped_nodes:
            node_status = "skipped"
        else:
            node_status = "pending"
        node = {
            "node_id": node_id,
            "name": NODES[node_id]["label"],
            "status": node_status,
            "version": publish_version,
        }
        if include_levels:
            node["levels"] = levels
        nodes.append(node)

    return {"order_id": order.id, "status": order.status, "nodes": nodes}


async def get_order_approval_node_detail(
    db: AsyncSession, order_id: int, node_id: int
) -> Optional[dict]:
    """Return the approval levels and records for exactly one workflow node."""
    if node_id not in NODES:
        return None
    order = await db.get(Order, order_id)
    if order is None:
        return None
    flow = await get_order_approval_flow(db, order_id, include_levels=True)
    if flow is None:
        return None
    node = next((item for item in flow["nodes"] if item["node_id"] == node_id), None)
    if node is None:
        return None
    rounds = await _get_approval_rounds(db, order, node_id, node["levels"])
    return {
        "order_id": flow["order_id"],
        "node_id": node["node_id"],
        "name": node["name"],
        "status": node["status"],
        "version": node["version"],
        "levels": node["levels"],
        "rounds": rounds,
    }


async def _get_approval_rounds(
    db: AsyncSession, order: Order, node_id: int, levels: list[dict]
) -> list[dict]:
    """Split a node's level records into each time it was entered."""
    entry_result = await db.execute(
        select(OrderHistory)
        .where(
            OrderHistory.order_id == order.id,
            OrderHistory.to_node == node_id,
            OrderHistory.action.in_(("submit", "approve", "reject")),
            or_(
                OrderHistory.action == "submit",
                OrderHistory.from_node != node_id,
            ),
        )
        .order_by(OrderHistory.created_at, OrderHistory.id)
    )
    entries = list(entry_result.scalars().all())
    if not entries:
        first_record_time = min(
            (
                record["created_at"]
                for level in levels
                for record in level["records"]
                if record["created_at"] is not None
            ),
            default=order.created_at,
        )
        entries = [type("ApprovalRoundStart", (), {"created_at": first_record_time})()]

    rounds = []
    for index, entry in enumerate(entries):
        starts_at = entry.created_at
        ends_at = entries[index + 1].created_at if index + 1 < len(entries) else None
        round_levels = []
        for level in levels:
            records = [
                record
                for record in level["records"]
                if (
                    record["created_at"] is None
                    or starts_at is None
                    or record["created_at"] >= starts_at
                )
                and (ends_at is None or record["created_at"] is None or record["created_at"] < ends_at)
            ]
            approved_count = sum(record["action"] == "approve" for record in records)
            if any(record["action"] == "reject" for record in records):
                status = "rejected"
            elif approved_count >= level["required_count"]:
                status = "completed"
            elif index == len(entries) - 1:
                status = level["status"]
            else:
                status = "pending"
            round_levels.append({
                **level,
                "records": records,
                "approved_count": approved_count,
                "status": status,
            })
        rounds.append({
            "round_number": index + 1,
            "started_at": starts_at,
            "levels": round_levels,
        })
    return rounds


async def get_order_level_info(db: AsyncSession, order_id: int) -> Optional[dict]:
    """Return the order's current level info for the detail page, or None.

    Includes `level_version` so the UI can show "v3" badges and admins
    can verify which config snapshot the order is bound to.
    """
    r = await db.execute(
        select(OrderCurrentLevel, NodeApprovalLevel)
        .join(NodeApprovalLevel, OrderCurrentLevel.current_level_id == NodeApprovalLevel.id)
        .where(OrderCurrentLevel.order_id == order_id)
    )
    row = r.first()
    if not row:
        return None
    ocl, lv = row
    return {
        "order_id": ocl.order_id,
        "node_id": ocl.node_id,
        "level_id": ocl.current_level_id,
        "level_version": ocl.level_version,
        "level_order": lv.level_order,
        "level_name": lv.name or f"级别{lv.level_order}",
        "approval_mode": lv.approval_mode,
        "required_count": lv.required_count,
        "approved_count": ocl.approved_count,
        "level_status": ocl.level_status,
        "reject_target": ocl.reject_target,
    }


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
