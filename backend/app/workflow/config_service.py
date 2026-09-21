"""Node-level workflow configuration and runtime rule lookup."""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.orders.models import Order
from app.workflow.config_models import WorkflowStageRule, WorkflowStageRuleAssignee
from app.workflow.inquiry_stages import STAGES, get_previous_material_stage, get_stage


@dataclass
class StageRuleInput:
    stage_code: str
    enabled: bool = True
    completion_modes: set[str] = field(default_factory=lambda: {"manual"})
    file_policy: str = "none"
    requires_project_no: bool = False
    complete_targets: set[str] = field(default_factory=set)
    reject_targets: set[str] = field(default_factory=set)
    special_targets: dict[str, set[str]] = field(default_factory=dict)
    reminder_recipients: set[str] = field(default_factory=set)
    assignee_user_ids: set[int] = field(default_factory=set)

    @classmethod
    def from_model(
        cls,
        rule: WorkflowStageRule,
        assignee_user_ids: set[int] | None = None,
    ) -> "StageRuleInput":
        return cls(
            stage_code=rule.stage_code,
            enabled=rule.enabled,
            completion_modes=_json_set(rule.completion_modes),
            file_policy=rule.file_policy,
            requires_project_no=rule.requires_project_no,
            complete_targets=_json_set(rule.complete_targets_json),
            reject_targets=_json_set(rule.reject_targets_json),
            special_targets=_json_target_map(rule.special_targets_json),
            reminder_recipients=_json_set(rule.reminder_recipients_json),
            assignee_user_ids=assignee_user_ids or set(),
        )


@dataclass(frozen=True)
class RuntimeStageRule:
    stage_code: str
    enabled: bool
    completion_modes: set[str]
    file_policy: str
    requires_project_no: bool
    complete_targets: set[str]
    reject_targets: set[str]
    special_targets: dict[str, set[str]]
    reminder_recipients: set[str]
    assignee_user_ids: set[int]


def _json_set(value: str | None) -> set[str]:
    if not value:
        return set()
    try:
        decoded = json.loads(value)
    except json.JSONDecodeError:
        return {item for item in value.split(",") if item}
    if isinstance(decoded, list):
        return {str(item) for item in decoded}
    if isinstance(decoded, str):
        return {item for item in decoded.split(",") if item}
    return set()


def _json_target_map(value: str | None) -> dict[str, set[str]]:
    if not value:
        return {}
    try:
        decoded = json.loads(value)
    except json.JSONDecodeError:
        return {}
    if not isinstance(decoded, dict):
        return {}
    return {
        str(key): {str(item) for item in items}
        for key, items in decoded.items()
        if isinstance(items, list)
    }


def _serialize_set(value: set[str]) -> str:
    return json.dumps(sorted(value), ensure_ascii=False)


def _serialize_targets(value: dict[str, set[str]]) -> str:
    return json.dumps(
        {key: sorted(targets) for key, targets in value.items()},
        ensure_ascii=False,
        sort_keys=True,
    )


def default_rule_for_stage(stage, admin_id: int) -> StageRuleInput:
    if stage is None:
        raise ValueError("节点不存在")
    if stage.status_source == "erp":
        completion_modes = {"erp"}
    elif stage.status_source == "system":
        completion_modes = {"auto"}
    else:
        completion_modes = {"manual"}
    previous = get_previous_material_stage(stage.code)
    file_policy = "edit" if stage.code == "inquiry_start" else ("edit_existing" if stage.allows_material_files else "none")
    return StageRuleInput(
        stage_code=stage.code,
        completion_modes=completion_modes,
        file_policy=file_policy,
        requires_project_no=stage.project_no_required,
        complete_targets={stage.next_code} if stage.next_code else set(),
        reject_targets={previous.code} if previous is not None else set(),
        special_targets={"skip": {stage.next_code}} if stage.allow_skip and stage.next_code else {},
        assignee_user_ids={admin_id} if "manual" in completion_modes else set(),
    )


def erp_pending_stage_codes(rules: list[StageRuleInput]) -> list[str]:
    """Compatibility helper; ERP is integrated and has no pending warning state."""
    del rules
    return []


async def _assignee_ids_for_rules(
    db: AsyncSession,
    rule_ids: set[int],
) -> dict[int, set[int]]:
    if not rule_ids:
        return {}
    rows = (
        await db.execute(
            select(WorkflowStageRuleAssignee.stage_rule_id, WorkflowStageRuleAssignee.user_id)
            .where(WorkflowStageRuleAssignee.stage_rule_id.in_(rule_ids))
        )
    ).all()
    result: dict[int, set[int]] = {}
    for rule_id, user_id in rows:
        result.setdefault(rule_id, set()).add(user_id)
    return result


async def list_stage_rules(db: AsyncSession) -> list[WorkflowStageRule]:
    rows = (await db.execute(select(WorkflowStageRule))).scalars().all()
    order = {stage.code: index for index, stage in enumerate(STAGES)}
    return sorted(rows, key=lambda rule: order.get(rule.stage_code, len(order)))


async def list_stage_rule_inputs(db: AsyncSession) -> list[StageRuleInput]:
    rules = await list_stage_rules(db)
    assignee_map = await _assignee_ids_for_rules(db, {rule.id for rule in rules})
    return [StageRuleInput.from_model(rule, assignee_map.get(rule.id, set())) for rule in rules]


async def get_stage_rule(db: AsyncSession, stage_code: str) -> StageRuleInput:
    rule = await db.scalar(
        select(WorkflowStageRule).where(WorkflowStageRule.stage_code == stage_code)
    )
    if rule is None or get_stage(stage_code) is None:
        raise LookupError("当前节点未配置流程规则")
    assignees = await _assignee_ids_for_rules(db, {rule.id})
    return StageRuleInput.from_model(rule, assignees.get(rule.id, set()))


async def ensure_stage_configs(db: AsyncSession, admin: User) -> list[StageRuleInput]:
    """Create missing node rules and fill only empty reject targets with defaults."""
    existing = {rule.stage_code: rule for rule in await list_stage_rules(db)}
    assignee_map = await _assignee_ids_for_rules(db, {rule.id for rule in existing.values()})
    for stage in STAGES:
        rule = existing.get(stage.code)
        if rule is None:
            default = default_rule_for_stage(stage, admin.id)
            rule = _rule_model(default)
            db.add(rule)
            await db.flush()
            for user_id in default.assignee_user_ids:
                db.add(WorkflowStageRuleAssignee(stage_rule_id=rule.id, user_id=user_id))
        else:
            if not assignee_map.get(rule.id) and "manual" in _json_set(rule.completion_modes):
                db.add(WorkflowStageRuleAssignee(stage_rule_id=rule.id, user_id=admin.id))
            if not rule.reject_targets_configured and not _json_set(rule.reject_targets_json):
                default = default_rule_for_stage(stage, admin.id)
                rule.reject_targets_json = _serialize_set(default.reject_targets)
    await db.flush()
    return await list_stage_rule_inputs(db)


def _rule_model(rule: StageRuleInput) -> WorkflowStageRule:
    return WorkflowStageRule(
        stage_code=rule.stage_code,
        enabled=rule.enabled,
        completion_modes=_serialize_set(rule.completion_modes),
        file_policy=rule.file_policy,
        requires_project_no=rule.requires_project_no,
        complete_targets_json=_serialize_set(rule.complete_targets),
        reject_targets_json=_serialize_set(rule.reject_targets),
        # Newly created rows contain generated defaults.  Only an explicit
        # node save should disable fallback filling for an empty target.
        reject_targets_configured=False,
        special_targets_json=_serialize_targets(rule.special_targets),
        reminder_recipients_json=_serialize_set(rule.reminder_recipients),
    )


async def update_stage_rule(db: AsyncSession, rule: StageRuleInput) -> StageRuleInput:
    _validate_stage_rule(rule)
    model = await db.scalar(
        select(WorkflowStageRule).where(WorkflowStageRule.stage_code == rule.stage_code)
    )
    if model is None:
        raise LookupError("当前节点未配置流程规则")
    model.enabled = rule.enabled
    model.completion_modes = _serialize_set(rule.completion_modes)
    model.file_policy = rule.file_policy
    model.requires_project_no = rule.requires_project_no
    model.complete_targets_json = _serialize_set(rule.complete_targets)
    model.reject_targets_json = _serialize_set(rule.reject_targets)
    model.reject_targets_configured = True
    model.special_targets_json = _serialize_targets(rule.special_targets)
    model.reminder_recipients_json = _serialize_set(rule.reminder_recipients)
    await db.flush()
    await db.execute(
        delete(WorkflowStageRuleAssignee).where(
            WorkflowStageRuleAssignee.stage_rule_id == model.id
        )
    )
    for user_id in rule.assignee_user_ids:
        db.add(WorkflowStageRuleAssignee(stage_rule_id=model.id, user_id=user_id))
    await db.flush()
    return await get_stage_rule(db, rule.stage_code)


def _validate_stage_rule(rule: StageRuleInput) -> None:
    catalogue = {stage.code for stage in STAGES}
    stage = get_stage(rule.stage_code)
    if stage is None:
        raise ValueError("节点不存在")
    if not rule.completion_modes <= {"manual", "erp", "auto"} or not rule.completion_modes:
        raise ValueError("节点的完成方式无效")
    if "auto" in rule.completion_modes and rule.stage_code != "case_closed":
        raise ValueError("只有结案节点允许系统自动完成")
    if rule.file_policy not in {"none", "view", "edit_existing", "upload", "edit"}:
        raise ValueError("节点的文件权限无效")
    targets = rule.complete_targets | rule.reject_targets
    for values in rule.special_targets.values():
        targets |= values
    if not targets <= catalogue:
        raise ValueError("目标节点无效")
    if "manual" in rule.completion_modes and not rule.assignee_user_ids:
        raise ValueError("人工节点必须配置处理人")


async def get_order_stage_rule(db: AsyncSession, order: Order) -> RuntimeStageRule:
    parsed = await get_stage_rule(db, order.current_stage_code or "")
    return RuntimeStageRule(
        stage_code=parsed.stage_code,
        enabled=parsed.enabled,
        completion_modes=parsed.completion_modes,
        file_policy=parsed.file_policy,
        requires_project_no=parsed.requires_project_no,
        complete_targets=parsed.complete_targets,
        reject_targets=parsed.reject_targets,
        special_targets=parsed.special_targets,
        reminder_recipients=parsed.reminder_recipients,
        assignee_user_ids=parsed.assignee_user_ids,
    )
