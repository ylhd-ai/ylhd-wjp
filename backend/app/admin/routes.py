"""Admin management API routes."""
import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, func, update
from app.db.session import get_db
from app.config import get_settings
from app.auth.middleware import require_admin
from app.auth.models import User, NodeTransition
from app.auth.routes import hash_password
from app.workflow.level_models import OrderStageAssignee

from app.workflow.inquiry_stages import STAGES
from app.workflow.graph import NODES
from app.admin import schemas
from app.admin.models import AdminAuditLog
from app.orders import service as order_service
from app.orders.models import NotificationOutbox, Order
from app.workflow import config_service
from app.workflow.config_models import (
    StageReminderLog, StageSlaRule, WorkflowConfigVersion, WorkflowStageRule, WorkflowStageRuleAssignee,
)

router = APIRouter(prefix="/api/admin", tags=["管理后台"])


async def _write_audit(db: AsyncSession, admin: User, action: str, target: str, detail: dict) -> None:
    """Persist an admin configuration audit record (who/when/what changed)."""
    db.add(AdminAuditLog(
        admin_id=admin.id,
        admin_name=admin.display_name or "",
        action=action,
        target=target,
        detail_json=json.dumps(detail, ensure_ascii=False, default=str),
    ))
    await db.flush()


async def _assigned_stage_codes_by_user(db: AsyncSession) -> dict[int, list[str]]:
    """Map user_id -> sorted stage codes the user handles in the published workflow version."""
    try:
        published = await config_service.get_published_version(db)
    except LookupError:
        return {}
    rows = (await db.execute(
        select(WorkflowStageRuleAssignee.user_id, WorkflowStageRule.stage_code)
        .join(WorkflowStageRule, WorkflowStageRule.id == WorkflowStageRuleAssignee.stage_rule_id)
        .where(WorkflowStageRule.workflow_version_id == published.id)
    )).all()
    mapping: dict[int, list[str]] = {}
    for user_id, stage_code in rows:
        mapping.setdefault(user_id, []).append(stage_code)
    return {user_id: sorted(set(codes)) for user_id, codes in mapping.items()}


@router.get("/config/stage-assignees", response_model=list[schemas.StageAssigneeOut])
async def list_stage_assignees(
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin),
):
    material_stages = list(STAGES)
    result = await db.execute(select(OrderStageAssignee))
    assignments: dict[str, list[int]] = {}
    for row in result.scalars():
        assignments.setdefault(row.stage_code, []).append(row.user_id)
    return [schemas.StageAssigneeOut(
        stage_code=stage.code, stage_name=stage.label, user_ids=assignments.get(stage.code, [])
    ) for stage in material_stages]


@router.put("/config/stage-assignees/{stage_code}", response_model=schemas.StageAssigneeOut)
async def update_stage_assignees(
    stage_code: str, body: schemas.StageAssigneeUpdate,
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin),
):
    stage = next((item for item in STAGES if item.code == stage_code), None)
    if stage is None:
        raise HTTPException(status_code=404, detail="资料节点不存在")
    user_ids = sorted(set(body.user_ids))
    if not user_ids:
        raise HTTPException(status_code=409, detail="资料节点至少需要一名处理人")
    count = await db.scalar(select(func.count(User.id)).where(User.id.in_(user_ids), User.is_active == True))
    if count != len(user_ids):
        raise HTTPException(status_code=409, detail="包含不存在或已禁用的用户")
    await db.execute(delete(OrderStageAssignee).where(OrderStageAssignee.stage_code == stage_code))
    db.add_all([OrderStageAssignee(stage_code=stage_code, user_id=user_id) for user_id in user_ids])
    return schemas.StageAssigneeOut(stage_code=stage.code, stage_name=stage.label, user_ids=user_ids)


# ── User Management ────────────────────────────────────────

@router.get("/users", response_model=list[schemas.AdminUserOut])
async def list_users(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """List users with their versioned workflow stage responsibilities."""
    assigned_codes = await _assigned_stage_codes_by_user(db)
    result = await db.execute(select(User).order_by(User.id))
    return [schemas.AdminUserOut(
        id=user.id,
        wecom_userid=user.wecom_userid,
        display_name=user.display_name,
        role=user.role,
        is_active=user.is_active,
        wecom_status=user.wecom_status,
        can_create_orders=user.can_create_orders,
        assigned_stage_codes=assigned_codes.get(user.id, []),
    ) for user in result.scalars().all()]


@router.put("/users/{user_id}", response_model=schemas.AdminUserOut)
async def update_user(
    user_id: int,
    body: schemas.AdminUserUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Update a user and keep the role model limited to administrators and handlers."""
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    before = {"role": user.role, "is_active": user.is_active, "can_create_orders": user.can_create_orders}
    if body.role is not None:
        if body.role not in {"admin", "viewer"}:
            raise HTTPException(status_code=409, detail="角色仅支持管理员或业务处理人")
        user.role = body.role
    if body.is_active is not None:
        user.is_active = body.is_active
    if body.can_create_orders is not None:
        user.can_create_orders = body.can_create_orders
    await db.flush()
    await _write_audit(db, current_user, "user_update", f"user:{user.id}", {
        "before": before,
        "after": {"role": user.role, "is_active": user.is_active, "can_create_orders": user.can_create_orders},
    })
    return schemas.AdminUserOut(
        id=user.id,
        wecom_userid=user.wecom_userid,
        display_name=user.display_name,
        role=user.role,
        is_active=user.is_active,
        wecom_status=user.wecom_status,
        can_create_orders=user.can_create_orders,
        assigned_stage_codes=(await _assigned_stage_codes_by_user(db)).get(user.id, []),
    )

@router.put("/users/{user_id}/password", response_model=dict)
async def reset_user_password(
    user_id: int,
    body: schemas.AdminUserPasswordReset,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Reset a local account password without exposing its hash."""
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    user.password_hash = hash_password(body.password)
    await db.flush()
    return {"message": "密码已重置"}


@router.post("/users/sync", response_model=dict)
async def sync_users(
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Sync users from WeChat Work (placeholder)."""
    return {"synced": 0, "message": "企微同步功能待接入通讯录API"}


# ── Config: Transitions ────────────────────────────────────

@router.get("/config/transitions", response_model=list[schemas.NodeTransitionOut])
async def list_transitions(
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """List all node transition rules."""
    result = await db.execute(select(NodeTransition).order_by(NodeTransition.id))
    return list(result.scalars().all())


@router.post("/config/transitions", response_model=schemas.NodeTransitionOut)
async def add_transition(
    body: schemas.NodeTransitionIn,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Add a node transition rule."""
    existing = await db.execute(
        select(NodeTransition).where(
            (NodeTransition.from_node == body.from_node) &
            (NodeTransition.to_node == body.to_node)
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="该跳转规则已存在")

    t = NodeTransition(from_node=body.from_node, to_node=body.to_node)
    db.add(t)
    await db.flush()
    return t


@router.delete("/config/transitions/{transition_id}", response_model=dict)
async def delete_transition(
    transition_id: int,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Delete a node transition rule."""
    result = await db.execute(
        select(NodeTransition).where(NodeTransition.id == transition_id)
    )
    t = result.scalar_one_or_none()
    if not t:
        raise HTTPException(status_code=404, detail="规则不存在")
    await db.delete(t)
    return {"ok": True}


# ── Versioned Workflow Administration ───────────────────────

_COMPLETION_MODE_TO_RUNTIME = {"manual": "manual", "erp": "erp", "automatic": "auto", "auto": "auto"}
_RECIPIENT_TYPES = {"assignee", "creator", "admin"}
_SLA_CALENDAR_MODES = {"natural", "working_day"}

def _stage_or_404(stage_code: str):
    stage = next((item for item in STAGES if item.code == stage_code), None)
    if stage is None:
        raise HTTPException(status_code=404, detail="节点不存在")
    return stage


def _to_workflow_version_out(version: WorkflowConfigVersion, warnings: list[str] | None = None) -> schemas.WorkflowVersionOut:
    return schemas.WorkflowVersionOut(
        id=version.id,
        version_no=version.version_no,
        status=version.status,
        created_by=version.created_by,
        published_by=version.published_by,
        created_at=version.created_at,
        published_at=version.published_at,
        warnings=warnings or [],
    )


def _to_stage_rule_out(rule: config_service.StageRuleInput) -> schemas.WorkflowStageRuleOut:
    stage = _stage_or_404(rule.stage_code)
    completion_modes = ["automatic" if mode == "auto" else mode for mode in sorted(rule.completion_modes)]
    return schemas.WorkflowStageRuleOut(
        stage_code=rule.stage_code,
        stage_name=stage.label,
        parent_node_id=stage.parent_node_id,
        enabled=rule.enabled,
        completion_modes=completion_modes,
        file_policy=rule.file_policy,
        requires_project_no=rule.requires_project_no,
        assignee_user_ids=sorted(rule.assignee_user_ids),
        complete_target_stage_codes=sorted(rule.complete_targets),
        reject_target_stage_codes=sorted(rule.reject_targets),
        special_target_stage_codes={key: sorted(value) for key, value in rule.special_targets.items()},
        reminder_recipients=sorted(rule.reminder_recipients),
    )


async def _to_workflow_detail_out(
    db: AsyncSession, version: WorkflowConfigVersion,
) -> schemas.WorkflowVersionDetailOut:
    rules = await config_service.list_version_rule_inputs(db, version.id)
    rules = await config_service.list_version_rule_inputs(db, version.id)
    version_out = _to_workflow_version_out(version).model_dump()
    version_out.pop("warnings", None)
    return schemas.WorkflowVersionDetailOut(
        **version_out,
        rules=[_to_stage_rule_out(rule) for rule in rules],
        warnings=_erp_pending_warnings(rules),
    )


def _erp_pending_warnings(rules: list[config_service.StageRuleInput]) -> list[str]:
    pending = config_service.erp_pending_stage_codes(rules)
    if not pending:
        return []
    labels = "、".join(_stage_or_404(code).label for code in pending)
    return [f"节点 {labels} 的完成方式依赖 ERP 同步，该能力尚未接入，当前仅管理员可代为完成这些节点。"]


async def _validate_active_assignees(db: AsyncSession, user_ids: set[int]) -> None:
    if not user_ids:
        return
    count = await db.scalar(
        select(func.count(User.id)).where(User.id.in_(user_ids), User.is_active.is_(True))
    )
    if count != len(user_ids):
        raise HTTPException(status_code=422, detail="处理人必须是已启用的系统用户")


async def _stage_rule_inputs_from_request(
    db: AsyncSession, rules: list[schemas.WorkflowStageRuleIn],
) -> list[config_service.StageRuleInput]:
    inputs: list[config_service.StageRuleInput] = []
    for rule in rules:
        runtime_modes: set[str] = set()
        for mode in rule.completion_modes:
            runtime_mode = _COMPLETION_MODE_TO_RUNTIME.get(mode)
            if runtime_mode is None:
                raise HTTPException(status_code=422, detail=f"节点 {rule.stage_code} 的完成方式无效")
            runtime_modes.add(runtime_mode)
        recipients = set(rule.reminder_recipients)
        if not recipients <= _RECIPIENT_TYPES:
            raise HTTPException(status_code=422, detail=f"节点 {rule.stage_code} 的提醒对象无效")
        assignee_ids = set(rule.assignee_user_ids)
        await _validate_active_assignees(db, assignee_ids)
        inputs.append(config_service.StageRuleInput(
            stage_code=rule.stage_code,
            enabled=rule.enabled,
            completion_modes=runtime_modes,
            file_policy=rule.file_policy,
            requires_project_no=rule.requires_project_no,
            complete_targets=set(rule.complete_target_stage_codes),
            reject_targets=set(rule.reject_target_stage_codes),
            special_targets={key: set(value) for key, value in rule.special_target_stage_codes.items()},
            reminder_recipients=recipients,
            assignee_user_ids=assignee_ids,
        ))
    return inputs


@router.get("/workflow/versions", response_model=list[schemas.WorkflowVersionOut])
async def list_workflow_versions(
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin),
):
    versions = (await db.execute(
        select(WorkflowConfigVersion).order_by(WorkflowConfigVersion.version_no.desc())
    )).scalars().all()
    return [_to_workflow_version_out(version) for version in versions]


@router.get("/workflow/draft", response_model=schemas.WorkflowVersionDetailOut)
async def get_workflow_draft(
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin),
):
    draft = await config_service.get_or_create_draft(db, admin)
    return await _to_workflow_detail_out(db, draft)


@router.put("/workflow/draft/rules", response_model=schemas.WorkflowVersionDetailOut)
async def replace_workflow_draft_rules(
    body: schemas.WorkflowDraftRulesUpdate,
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin),
):
    draft = await config_service.get_or_create_draft(db, admin)
    try:
        await config_service.replace_draft_rules(
            db,
            draft,
            await _stage_rule_inputs_from_request(db, body.rules),
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return await _to_workflow_detail_out(db, draft)


@router.post("/workflow/draft/publish", response_model=schemas.WorkflowVersionOut)
async def publish_workflow_draft(
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin),
):
    draft = await config_service.get_or_create_draft(db, admin)
    try:
        published = await config_service.publish_draft(db, draft, admin)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    rules = await config_service.list_version_rules(db, published.id)
    rule_inputs = await config_service.list_version_rule_inputs(db, published.id)
    await _write_audit(db, admin, "workflow_publish", f"workflow_version:{published.version_no}", {
        "version_id": published.id,
        "version_no": published.version_no,
        "rule_count": len(rules),
        "erp_pending_stages": config_service.erp_pending_stage_codes(rule_inputs),
    })
    return _to_workflow_version_out(published, warnings=_erp_pending_warnings(rule_inputs))


@router.get("/workflow/versions/{version_id}", response_model=schemas.WorkflowVersionDetailOut)
async def get_workflow_version(
    version_id: int,
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin),
):
    version = await db.get(WorkflowConfigVersion, version_id)
    if version is None:
        raise HTTPException(status_code=404, detail="流程版本不存在")
    return await _to_workflow_detail_out(db, version)


async def _ensure_sla_rules(db: AsyncSession, admin: User) -> None:
    existing = {
        row.stage_code
        for row in (await db.execute(select(StageSlaRule.stage_code))).all()
    }
    for stage in STAGES:
        if stage.code not in existing:
            db.add(StageSlaRule(
                stage_code=stage.code,
                limit_minutes=480,
                calendar_mode="natural",
                first_remind_minutes=360,
                overdue_repeat_minutes=60,
                recipient_types_json=json.dumps(["assignee"], ensure_ascii=False),
                updated_by=admin.id,
            ))
    await db.flush()


def _parse_recipient_types(value: str | None) -> list[str]:
    try:
        result = json.loads(value or "[]")
    except json.JSONDecodeError:
        return []
    return [str(item) for item in result] if isinstance(result, list) else []


def _to_sla_rule_out(rule: StageSlaRule) -> schemas.StageSlaRuleOut:
    stage = _stage_or_404(rule.stage_code)
    return schemas.StageSlaRuleOut(
        stage_code=rule.stage_code,
        stage_name=stage.label,
        limit_minutes=rule.limit_minutes,
        calendar_mode=rule.calendar_mode,
        first_remind_minutes=rule.first_remind_minutes,
        overdue_repeat_minutes=rule.overdue_repeat_minutes,
        recipient_types=_parse_recipient_types(rule.recipient_types_json),
    )


@router.get("/sla-rules", response_model=list[schemas.StageSlaRuleOut])
async def list_sla_rules(
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin),
):
    await _ensure_sla_rules(db, admin)
    by_code = {
        row.stage_code: row
        for row in (await db.execute(select(StageSlaRule))).scalars().all()
    }
    return [_to_sla_rule_out(by_code[stage.code]) for stage in STAGES]


@router.put("/sla-rules/{stage_code}", response_model=schemas.StageSlaRuleOut)
async def update_sla_rule(
    stage_code: str,
    body: schemas.StageSlaRuleUpdate,
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin),
):
    _stage_or_404(stage_code)
    if body.calendar_mode not in _SLA_CALENDAR_MODES:
        raise HTTPException(status_code=422, detail="时限计算口径无效")
    if body.first_remind_minutes is not None and body.first_remind_minutes > body.limit_minutes:
        raise HTTPException(status_code=422, detail="首次提醒时间不能晚于节点时限")
    if not set(body.recipient_types) <= _RECIPIENT_TYPES:
        raise HTTPException(status_code=422, detail="提醒对象无效")
    await _ensure_sla_rules(db, admin)
    rule = await db.get(StageSlaRule, stage_code)
    before = {
        "limit_minutes": rule.limit_minutes,
        "calendar_mode": rule.calendar_mode,
        "first_remind_minutes": rule.first_remind_minutes,
        "overdue_repeat_minutes": rule.overdue_repeat_minutes,
        "recipient_types": _parse_recipient_types(rule.recipient_types_json),
    }
    rule.limit_minutes = body.limit_minutes
    rule.calendar_mode = body.calendar_mode
    rule.first_remind_minutes = body.first_remind_minutes
    rule.overdue_repeat_minutes = body.overdue_repeat_minutes
    rule.recipient_types_json = json.dumps(body.recipient_types, ensure_ascii=False)
    rule.updated_by = admin.id
    await db.flush()
    await _write_audit(db, admin, "sla_rule_update", f"stage:{stage_code}", {
        "before": before,
        "after": {
            "limit_minutes": rule.limit_minutes,
            "calendar_mode": rule.calendar_mode,
            "first_remind_minutes": rule.first_remind_minutes,
            "overdue_repeat_minutes": rule.overdue_repeat_minutes,
            "recipient_types": body.recipient_types,
        },
    })
    return _to_sla_rule_out(rule)


@router.get("/reminder-logs", response_model=schemas.ReminderLogPageOut)
async def list_reminder_logs(
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin),
):
    if page < 1 or page_size < 1 or page_size > 100:
        raise HTTPException(status_code=422, detail="分页参数无效")
    total = await db.scalar(select(func.count(StageReminderLog.id))) or 0
    rows = (await db.execute(
        select(StageReminderLog, Order, NotificationOutbox.status)
        .join(Order, Order.id == StageReminderLog.order_id)
        .outerjoin(NotificationOutbox, NotificationOutbox.id == StageReminderLog.outbox_id)
        .order_by(StageReminderLog.created_at.desc(), StageReminderLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )).all()
    items = []
    for log, order, outbox_status in rows:
        stage = _stage_or_404(log.stage_code)
        recipients = _parse_recipient_types(log.recipients_json)
        items.append(schemas.ReminderLogOut(
            id=log.id,
            order_id=log.order_id,
            inquiry_no=order.inquiry_no,
            stage_code=log.stage_code,
            stage_name=stage.label,
            reminder_type=log.reminder_type,
            trigger_at=log.trigger_at,
            recipients=recipients,
            recipient_count=len(recipients),
            outbox_id=log.outbox_id,
            outbox_status=outbox_status,
            created_at=log.created_at,
        ))
    return schemas.ReminderLogPageOut(items=items, total=total, page=page, page_size=page_size)


@router.get("/wecom/status", response_model=schemas.WeComIntegrationStatusOut)
async def get_wecom_status(
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin),
):
    """Expose only integration prerequisites; no contact sync, OAuth or secrets."""
    return schemas.WeComIntegrationStatusOut(
        integration_state="pending",
        trusted_domain_required=True,
        https_required=True,
        callback_path="/api/auth/wecom/callback",
    )


@router.get("/erp/config", response_model=schemas.ErpConfigOut)
async def get_erp_config(
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin),
):
    """Read-only ERP integration settings; credentials stay in environment variables."""
    settings = get_settings()
    return schemas.ErpConfigOut(
        erp_enabled=settings.erp_enabled,
        status_sync_interval_minutes=settings.erp_status_sync_interval_minutes,
        material_sync_interval_minutes=settings.erp_material_sync_interval_minutes,
        material_sync_scan_seconds=settings.erp_material_sync_scan_seconds,
        kingdee_configured=bool(settings.kingdee_base_url and settings.kingdee_username),
        kingdee_base_url=settings.kingdee_base_url,
        hint="修改配置请编辑部署环境变量（.env）后重启 backend 容器生效；账号密码不在此显示。",
    )
