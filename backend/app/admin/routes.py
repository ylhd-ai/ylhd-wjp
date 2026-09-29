"""Admin management API routes."""
import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin import schemas
from app.admin.models import AdminAuditLog
from app.auth.middleware import require_admin
from app.auth.models import Department, NodeTransition, User
from app.db.session import get_db
from app.orders.models import NotificationOutbox, Order, OrderHistory
from app.workflow import config_service, reminder_service
from app.workflow.inquiry_stages import STAGES
from app.workflow.level_models import OrderStageAssignee
from app.workflow.config_models import ReminderEscalationSettings, StageReminderLog, StageSlaRule, WorkflowStageRule, WorkflowStageRuleAssignee
from app.workflow.calendar_models import WorkCalendar
from app.wecom import service as wecom_service
from app.wecom.client import WeComApiError, WeComClient

router = APIRouter(prefix="/api/admin", tags=["管理后台"])
_RECIPIENT_TYPES = {"assignee", "creator", "admin"}
_SLA_CALENDAR_MODES = {"natural", "working_day"}
_COMPLETION_MODE_TO_RUNTIME = {"manual": "manual", "erp": "erp", "automatic": "auto", "auto": "auto"}
_RUNTIME_MODE_TO_API = {"manual": "manual", "erp": "erp", "auto": "automatic"}
_PHASE_LABELS = {1: "询案阶段", 2: "立项开发阶段", 3: "PMC 阶段", 4: "生产阶段", 5: "出货阶段", 6: "结案完成阶段"}


async def _write_audit(db: AsyncSession, admin: User, action: str, target: str, detail: dict) -> None:
    db.add(AdminAuditLog(
        admin_id=admin.id,
        admin_name=admin.display_name or "",
        action=action,
        target=target,
        detail_json=json.dumps(detail, ensure_ascii=False, default=str),
    ))
    await db.flush()


def _stage_or_404(stage_code: str):
    stage = next((item for item in STAGES if item.code == stage_code), None)
    if stage is None:
        raise HTTPException(status_code=404, detail="节点不存在")
    return stage


async def _assigned_stage_codes_by_user(db: AsyncSession) -> dict[int, list[str]]:
    rows = (await db.execute(
        select(WorkflowStageRuleAssignee.user_id, WorkflowStageRule.stage_code)
        .join(WorkflowStageRule, WorkflowStageRule.id == WorkflowStageRuleAssignee.stage_rule_id)
    )).all()
    mapping: dict[int, list[str]] = {}
    for user_id, stage_code in rows:
        mapping.setdefault(user_id, []).append(stage_code)
    return {user_id: sorted(set(codes)) for user_id, codes in mapping.items()}


@router.get("/config/stage-assignees", response_model=list[schemas.StageAssigneeOut])
async def list_stage_assignees(db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    del admin
    result = await db.execute(select(OrderStageAssignee))
    assignments: dict[str, list[int]] = {}
    for row in result.scalars():
        assignments.setdefault(row.stage_code, []).append(row.user_id)
    return [schemas.StageAssigneeOut(stage_code=stage.code, stage_name=stage.label, user_ids=assignments.get(stage.code, [])) for stage in STAGES]


@router.put("/config/stage-assignees/{stage_code}", response_model=schemas.StageAssigneeOut)
async def update_stage_assignees(stage_code: str, body: schemas.StageAssigneeUpdate, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    del admin
    stage = _stage_or_404(stage_code)
    user_ids = sorted(set(body.user_ids))
    if not user_ids:
        raise HTTPException(status_code=409, detail="节点至少需要一名处理人")
    count = await db.scalar(select(func.count(User.id)).where(User.id.in_(user_ids), User.is_active.is_(True)))
    if count != len(user_ids):
        raise HTTPException(status_code=409, detail="包含不存在或已禁用的用户")
    await db.execute(delete(OrderStageAssignee).where(OrderStageAssignee.stage_code == stage_code))
    db.add_all([OrderStageAssignee(stage_code=stage_code, user_id=user_id) for user_id in user_ids])
    return schemas.StageAssigneeOut(stage_code=stage.code, stage_name=stage.label, user_ids=user_ids)


@router.get("/users", response_model=list[schemas.AdminUserOut])
async def list_users(db: AsyncSession = Depends(get_db), current_user: User = Depends(require_admin)):
    del current_user
    assigned_codes = await _assigned_stage_codes_by_user(db)
    result = await db.execute(select(User).where(User.role != "developer_admin").order_by(User.id))
    return [schemas.AdminUserOut(
        id=user.id, wecom_userid=user.wecom_userid, display_name=user.display_name,
        role=user.role, is_active=user.is_active, wecom_status=user.wecom_status,
        can_create_orders=user.can_create_orders, department_id=user.department_id, wecom_synced_at=user.wecom_synced_at, assigned_stage_codes=assigned_codes.get(user.id, []),
    ) for user in result.scalars().all()]


@router.put("/users/{user_id}", response_model=schemas.AdminUserOut)
async def update_user(user_id: int, body: schemas.AdminUserUpdate, db: AsyncSession = Depends(get_db), current_user: User = Depends(require_admin)):
    user = await db.get(User, user_id)
    if user is None or user.role == "developer_admin":
        raise HTTPException(status_code=404, detail="业务用户不存在")
    if body.department_id is not None and await db.get(Department, body.department_id) is None:
        raise HTTPException(status_code=422, detail="部门不存在")
    before = {"role": user.role, "can_create_orders": user.can_create_orders}
    if body.role is not None and body.role != "admin" and user.role == "admin":
        active_admins = await db.scalar(select(func.count(User.id)).where(User.role == "admin", User.is_active.is_(True))) or 0
        if active_admins <= 1:
            raise HTTPException(status_code=409, detail="系统至少保留一名业务管理员")
        if body.role not in {"admin", "user", "viewer", "approver"}:
            raise HTTPException(status_code=409, detail="角色无效")
    if body.role is not None:
        user.role = "user" if body.role in {"viewer", "approver"} else body.role
    if body.can_create_orders is not None:
        user.can_create_orders = body.can_create_orders
    user.department_id = body.department_id
    await db.flush()
    await _write_audit(db, current_user, "user_update", f"user:{user.id}", {"before": before, "after": {"role": user.role, "can_create_orders": user.can_create_orders}})
    return schemas.AdminUserOut(
        id=user.id, wecom_userid=user.wecom_userid, display_name=user.display_name,
        role=user.role, is_active=user.is_active, wecom_status=user.wecom_status,
        can_create_orders=user.can_create_orders, department_id=user.department_id, wecom_synced_at=user.wecom_synced_at, assigned_stage_codes=(await _assigned_stage_codes_by_user(db)).get(user.id, []),
    )


@router.post("/wecom/sync-users", response_model=dict)
async def sync_wecom_users(db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    try:
        async with WeComClient() as client:
            external_users = await client.list_users()
        result = await wecom_service.sync_users(db, external_users)
        await _write_audit(db, admin, "wecom_user_sync", "wecom:contacts", result.__dict__)
        return {**result.__dict__, "synced_at": result.synced_at.isoformat()}
    except WeComApiError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error


@router.get("/wecom/handover-gaps", response_model=list[schemas.HandoverGapOut])
async def list_wecom_handover_gaps(db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    del admin
    return [schemas.HandoverGapOut(**gap.__dict__) for gap in await wecom_service.get_handover_gaps(db)]


@router.post("/wecom/handover/{stage_code}", response_model=dict)
async def update_wecom_handover(stage_code: str, body: schemas.HandoverUpdate, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    try:
        await wecom_service.add_handover_assignee(db, stage_code=stage_code, user_id=body.replacement_user_id)
    except (LookupError, ValueError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    await _write_audit(db, admin, "wecom_handover", f"stage:{stage_code}", body.model_dump())
    return {"stage_code": stage_code, "replacement_user_id": body.replacement_user_id, "message": "人员交接已完成"}


@router.get("/config/transitions", response_model=list[schemas.NodeTransitionOut])
async def list_transitions(db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    del admin
    return list((await db.execute(select(NodeTransition).order_by(NodeTransition.id))).scalars().all())


@router.post("/config/transitions", response_model=schemas.NodeTransitionOut)
async def add_transition(body: schemas.NodeTransitionIn, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    del admin
    existing = await db.scalar(select(NodeTransition).where(NodeTransition.from_node == body.from_node, NodeTransition.to_node == body.to_node))
    if existing:
        raise HTTPException(status_code=409, detail="该跳转规则已存在")
    transition = NodeTransition(from_node=body.from_node, to_node=body.to_node)
    db.add(transition)
    await db.flush()
    return transition


@router.delete("/config/transitions/{transition_id}", response_model=dict)
async def delete_transition(transition_id: int, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    del admin
    transition = await db.scalar(select(NodeTransition).where(NodeTransition.id == transition_id))
    if transition is None:
        raise HTTPException(status_code=404, detail="规则不存在")
    await db.delete(transition)
    return {"ok": True}


async def _display_names(db: AsyncSession, user_ids: set[int]) -> dict[int, str]:
    if not user_ids:
        return {}
    rows = await db.execute(select(User.id, User.display_name).where(User.id.in_(user_ids)))
    return {user_id: display_name for user_id, display_name in rows.all()}


async def _to_stage_rule_out(db: AsyncSession, rule: config_service.StageRuleInput) -> schemas.WorkflowStageRuleOut:
    stage = _stage_or_404(rule.stage_code)
    names = await _display_names(db, {rule.updated_by} if rule.updated_by else set())
    return schemas.WorkflowStageRuleOut(
        stage_code=rule.stage_code, stage_name=stage.label, parent_node_id=stage.parent_node_id,
        enabled=rule.enabled, completion_modes=[_RUNTIME_MODE_TO_API.get(mode, mode) for mode in sorted(rule.completion_modes)],
        file_policy=rule.file_policy, requires_project_no=rule.requires_project_no,
        assignee_user_ids=sorted(rule.assignee_user_ids), complete_target_stage_codes=sorted(rule.complete_targets),
        reject_target_stage_codes=sorted(rule.reject_targets),
        special_target_stage_codes={key: sorted(value) for key, value in rule.special_targets.items()},
        updated_by_name=names.get(rule.updated_by, "系统初始化"),
        updated_at=rule.updated_at,
    )


def _stage_rule_input_from_request(body: schemas.WorkflowStageRuleIn) -> config_service.StageRuleInput:
    runtime_modes = {_COMPLETION_MODE_TO_RUNTIME.get(mode, mode) for mode in body.completion_modes}
    return config_service.StageRuleInput(
        stage_code=body.stage_code, enabled=body.enabled, completion_modes=runtime_modes,
        file_policy=body.file_policy, requires_project_no=body.requires_project_no,
        complete_targets=set(body.complete_target_stage_codes), reject_targets=set(body.reject_target_stage_codes),
        special_targets={key: set(value) for key, value in body.special_target_stage_codes.items()},
        assignee_user_ids=set(body.assignee_user_ids),
    )


async def _validate_active_assignees(db: AsyncSession, user_ids: set[int]) -> None:
    if not user_ids:
        return
    count = await db.scalar(select(func.count(User.id)).where(User.id.in_(user_ids), User.is_active.is_(True)))
    if count != len(user_ids):
        raise HTTPException(status_code=422, detail="处理人必须是已启用的系统用户")


async def _validate_escalation_recipient(
    db: AsyncSession,
    *,
    enabled: bool,
    mode: str,
    user_ids: list[int],
    label: str,
) -> None:
    if not enabled:
        return
    if mode not in {"wecom_leader", "manual"}:
        raise HTTPException(status_code=422, detail=f"{label}提醒人来源无效")
    if mode == "manual":
        if not user_ids:
            raise HTTPException(status_code=422, detail=f"{label}提醒人不能为空")
        await _validate_active_assignees(db, set(user_ids))


@router.get("/config/stages", response_model=list[schemas.WorkflowStageRuleOut])
async def list_stage_configs(db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    return [await _to_stage_rule_out(db, rule) for rule in await config_service.ensure_stage_configs(db, admin)]


@router.put("/config/stages/{stage_code}", response_model=schemas.WorkflowStageRuleOut)
async def update_stage_config(stage_code: str, body: schemas.WorkflowStageRuleIn, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    _stage_or_404(stage_code)
    if body.stage_code != stage_code:
        raise HTTPException(status_code=422, detail="节点编码与请求路径不一致")
    await _validate_active_assignees(db, set(body.assignee_user_ids))
    await config_service.ensure_stage_configs(db, admin)
    try:
        updated = await config_service.update_stage_rule(db, _stage_rule_input_from_request(body), updated_by=admin.id)
    except (ValueError, LookupError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    await _write_audit(db, admin, "workflow_stage_update", f"stage:{stage_code}", body.model_dump())
    return await _to_stage_rule_out(db, updated)


async def _ensure_sla_rules(db: AsyncSession, admin: User) -> None:
    default_calendar_id = await db.scalar(select(WorkCalendar.id).where(WorkCalendar.is_default.is_(True), WorkCalendar.is_active.is_(True)).order_by(WorkCalendar.id))
    escalation_defaults = await _get_or_create_escalation_settings(db, admin)
    existing = {row.stage_code for row in (await db.execute(select(StageSlaRule.stage_code))).all()}
    for stage in STAGES:
        if stage.code not in existing:
            db.add(StageSlaRule(stage_code=stage.code, limit_minutes=480, calendar_mode="working_day" if default_calendar_id else "natural", calendar_id=default_calendar_id, first_remind_minutes=360, overdue_repeat_minutes=60, recipient_types_json=json.dumps(["assignee"], ensure_ascii=False), second_escalation_delay_minutes=escalation_defaults.second_delay_minutes, third_escalation_delay_minutes=escalation_defaults.third_delay_minutes, updated_by=admin.id))
    await db.flush()


def _parse_recipient_types(value: str | None) -> list[str]:
    try:
        parsed = json.loads(value or "[]")
    except json.JSONDecodeError:
        return []
    return [str(item) for item in parsed] if isinstance(parsed, list) else []


def _to_sla_rule_out(rule: StageSlaRule, updated_by_name: str = "系统初始化") -> schemas.StageSlaRuleOut:
    stage = _stage_or_404(rule.stage_code)
    return schemas.StageSlaRuleOut(stage_code=rule.stage_code, stage_name=stage.label, parent_node_id=stage.parent_node_id, limit_minutes=rule.limit_minutes, calendar_mode=rule.calendar_mode, first_remind_minutes=rule.first_remind_minutes, overdue_repeat_minutes=rule.overdue_repeat_minutes, recipient_types=_parse_recipient_types(rule.recipient_types_json), department_id=rule.department_id, calendar_id=rule.calendar_id, updated_by_name=updated_by_name, updated_at=rule.updated_at)


def _to_sla_rule_out_with_escalation(rule: StageSlaRule, updated_by_name: str = "系统初始化") -> schemas.StageSlaRuleOut:
    stage = _stage_or_404(rule.stage_code)
    return schemas.StageSlaRuleOut(
        stage_code=rule.stage_code,
        stage_name=stage.label,
        parent_node_id=stage.parent_node_id,
        limit_minutes=rule.limit_minutes,
        calendar_mode=rule.calendar_mode,
        first_remind_minutes=rule.first_remind_minutes,
        overdue_repeat_minutes=rule.overdue_repeat_minutes,
        recipient_types=_parse_recipient_types(rule.recipient_types_json),
        department_id=rule.department_id,
        calendar_id=rule.calendar_id,
        second_escalation_enabled=rule.second_escalation_enabled,
        second_escalation_delay_minutes=rule.second_escalation_delay_minutes,
        second_recipient_mode=rule.second_recipient_mode,
        second_manual_recipient_user_ids=json.loads(rule.second_manual_recipient_user_ids_json or "[]"),
        third_escalation_enabled=rule.third_escalation_enabled,
        third_escalation_delay_minutes=rule.third_escalation_delay_minutes,
        third_recipient_mode=rule.third_recipient_mode,
        third_manual_recipient_user_ids=json.loads(rule.third_manual_recipient_user_ids_json or "[]"),
        updated_by_name=updated_by_name,
        updated_at=rule.updated_at,
    )


async def _get_or_create_escalation_settings(db: AsyncSession, admin: User) -> ReminderEscalationSettings:
    settings = await db.get(ReminderEscalationSettings, 1)
    if settings is None:
        settings = ReminderEscalationSettings(id=1, second_delay_minutes=60, third_delay_minutes=120, updated_by=admin.id)
        db.add(settings)
        await db.flush()
    return settings


@router.get("/reminder-escalation-settings", response_model=schemas.ReminderEscalationSettingsOut)
async def get_reminder_escalation_settings(db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    settings = await _get_or_create_escalation_settings(db, admin)
    names = await _display_names(db, {settings.updated_by} if settings.updated_by else set())
    return schemas.ReminderEscalationSettingsOut(
        second_delay_minutes=settings.second_delay_minutes,
        third_delay_minutes=settings.third_delay_minutes,
        updated_by_name=names.get(settings.updated_by, "系统初始化"),
        updated_at=settings.updated_at,
    )


@router.put("/reminder-escalation-settings", response_model=schemas.ReminderEscalationSettingsOut)
async def update_reminder_escalation_settings(body: schemas.ReminderEscalationSettingsUpdate, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    settings = await _get_or_create_escalation_settings(db, admin)
    previous_second = settings.second_delay_minutes
    previous_third = settings.third_delay_minutes
    settings.second_delay_minutes = body.second_delay_minutes
    settings.third_delay_minutes = body.third_delay_minutes
    settings.updated_by = admin.id
    rules = (await db.execute(select(StageSlaRule))).scalars().all()
    for rule in rules:
        if rule.second_escalation_delay_minutes == previous_second:
            rule.second_escalation_delay_minutes = body.second_delay_minutes
        if rule.third_escalation_delay_minutes == previous_third:
            rule.third_escalation_delay_minutes = body.third_delay_minutes
    await db.flush()
    await db.refresh(settings)
    await _write_audit(db, admin, "reminder_escalation_settings_update", "reminder:escalation", body.model_dump())
    return schemas.ReminderEscalationSettingsOut(
        second_delay_minutes=settings.second_delay_minutes,
        third_delay_minutes=settings.third_delay_minutes,
        updated_by_name=admin.display_name or "系统管理员",
        updated_at=settings.updated_at,
    )

@router.get("/sla-rules", response_model=list[schemas.StageSlaRuleOut])
async def list_sla_rules(db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    await _ensure_sla_rules(db, admin)
    by_code = {row.stage_code: row for row in (await db.execute(select(StageSlaRule))).scalars().all()}
    names = await _display_names(db, {rule.updated_by for rule in by_code.values() if rule.updated_by})
    return [_to_sla_rule_out_with_escalation(by_code[stage.code], names.get(by_code[stage.code].updated_by, "系统初始化")) for stage in STAGES]

@router.put("/sla-rules/{stage_code}", response_model=schemas.StageSlaRuleOut)
async def update_sla_rule(stage_code: str, body: schemas.StageSlaRuleUpdate, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    _stage_or_404(stage_code)
    await _validate_escalation_recipient(db, enabled=body.second_escalation_enabled, mode=body.second_recipient_mode, user_ids=body.second_manual_recipient_user_ids, label="二级")
    await _validate_escalation_recipient(db, enabled=body.third_escalation_enabled, mode=body.third_recipient_mode, user_ids=body.third_manual_recipient_user_ids, label="三级")
    if body.calendar_mode not in _SLA_CALENDAR_MODES or (body.first_remind_minutes is not None and body.first_remind_minutes > body.limit_minutes) or not set(body.recipient_types) <= _RECIPIENT_TYPES:
        raise HTTPException(status_code=422, detail="时限或提醒配置无效")
    await _ensure_sla_rules(db, admin)
    rule = await db.get(StageSlaRule, stage_code)
    rule.limit_minutes = body.limit_minutes
    rule.calendar_mode = body.calendar_mode
    rule.first_remind_minutes = body.first_remind_minutes
    rule.overdue_repeat_minutes = body.overdue_repeat_minutes
    rule.recipient_types_json = json.dumps(body.recipient_types, ensure_ascii=False)
    rule.department_id = body.department_id
    rule.calendar_id = body.calendar_id
    rule.second_escalation_enabled = body.second_escalation_enabled
    rule.second_escalation_delay_minutes = body.second_escalation_delay_minutes
    rule.second_recipient_mode = body.second_recipient_mode
    rule.second_manual_recipient_user_ids_json = json.dumps(body.second_manual_recipient_user_ids, ensure_ascii=False)
    rule.third_escalation_enabled = body.third_escalation_enabled
    rule.third_escalation_delay_minutes = body.third_escalation_delay_minutes
    rule.third_recipient_mode = body.third_recipient_mode
    rule.third_manual_recipient_user_ids_json = json.dumps(body.third_manual_recipient_user_ids, ensure_ascii=False)
    rule.updated_by = admin.id
    await db.flush()
    await db.refresh(rule)
    await _write_audit(db, admin, "sla_rule_update", f"stage:{stage_code}", body.model_dump())
    return _to_sla_rule_out_with_escalation(rule, admin.display_name or "系统管理员")


@router.get("/reminder-logs", response_model=schemas.ReminderLogPageOut)
async def list_reminder_logs(page: int = 1, page_size: int = 20, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    del admin
    if page < 1 or page_size < 1 or page_size > 100:
        raise HTTPException(status_code=422, detail="分页参数无效")
    overdue_filter = StageReminderLog.reminder_type.in_(("overdue", "overdue_escalation_2", "overdue_escalation_3"))
    total = await db.scalar(select(func.count(StageReminderLog.id)).where(overdue_filter)) or 0
    rows = (await db.execute(select(StageReminderLog, Order, NotificationOutbox.status).join(Order, Order.id == StageReminderLog.order_id).outerjoin(NotificationOutbox, NotificationOutbox.id == StageReminderLog.outbox_id).where(overdue_filter).order_by(StageReminderLog.trigger_at.desc(), StageReminderLog.id.desc()).offset((page - 1) * page_size).limit(page_size))).all()
    items = []
    order_ids = {order.id for _, order, _ in rows}
    histories_by_order: dict[int, list[OrderHistory]] = {}
    if order_ids:
        history_rows = await db.execute(
            select(OrderHistory)
            .where(OrderHistory.order_id.in_(order_ids))
            .order_by(OrderHistory.created_at.asc(), OrderHistory.id.asc())
        )
        for history in history_rows.scalars().all():
            histories_by_order.setdefault(history.order_id, []).append(history)
    assignee_ids_by_log: dict[int, list[int]] = {}
    all_assignee_ids: set[int] = set()
    for log, _, _ in rows:
        try:
            assignee_ids = [int(value) for value in json.loads(log.assignee_user_ids_json or "[]")]
        except (TypeError, ValueError, json.JSONDecodeError):
            assignee_ids = []
        assignee_ids_by_log[log.id] = assignee_ids
        all_assignee_ids.update(assignee_ids)
    assignee_names = await _display_names(db, all_assignee_ids)
    for log, order, outbox_status in rows:
        current_status, completed_at = reminder_service.resolve_reminder_status(
            log,
            order,
            histories_by_order.get(order.id, []),
        )
        stage = _stage_or_404(log.stage_code)
        recipients = _parse_recipient_types(log.recipients_json)
        items.append(schemas.ReminderLogOut(id=log.id, order_id=log.order_id, inquiry_no=order.inquiry_no, project_no=order.project_no, phase_name=_PHASE_LABELS.get(stage.parent_node_id, "其他阶段"), stage_code=log.stage_code, stage_name=stage.label, reminder_type=log.reminder_type, assignees=[assignee_names[user_id] for user_id in assignee_ids_by_log[log.id] if user_id in assignee_names], deadline_at=log.deadline_at or log.trigger_at, trigger_at=log.trigger_at, completed_at=completed_at, current_status=current_status, recipients=recipients, recipient_count=len(recipients), escalation_level=log.escalation_level, recipient_source=log.recipient_source, skip_reason=log.skip_reason, outbox_id=log.outbox_id, outbox_status=outbox_status))
    return schemas.ReminderLogPageOut(items=items, total=total, page=page, page_size=page_size)
