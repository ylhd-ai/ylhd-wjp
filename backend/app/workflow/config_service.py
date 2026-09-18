"""Workflow configuration snapshots and runtime rule lookup."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.orders.models import Order
from app.workflow.config_models import (
    WorkflowConfigVersion,
    WorkflowStageRule,
    WorkflowStageRuleAssignee,
)
from app.workflow.inquiry_stages import STAGES, get_stage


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
    def from_model(cls, rule: WorkflowStageRule, assignee_user_ids: set[int] | None = None) -> "StageRuleInput":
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
    workflow_version_id: int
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
    return json.dumps({key: sorted(targets) for key, targets in value.items()}, ensure_ascii=False, sort_keys=True)


def _default_rule(stage, admin_id: int) -> StageRuleInput:
    if stage.status_source == "erp_placeholder":
        completion_modes = {"erp"}
    elif stage.status_source == "system":
        completion_modes = {"auto"}
    else:
        completion_modes = {"manual"}
    return StageRuleInput(
        stage_code=stage.code,
        completion_modes=completion_modes,
        file_policy="edit" if stage.allows_material_files else "none",
        requires_project_no=stage.project_no_required,
        complete_targets={stage.next_code} if stage.next_code else set(),
        special_targets={"skip": {stage.next_code}} if stage.allow_skip and stage.next_code else {},
        assignee_user_ids={admin_id} if "manual" in completion_modes else set(),
    )


def erp_pending_stage_codes(rules: list[StageRuleInput]) -> list[str]:
    """Stages whose completion waits on the not-yet-wired Kingdee sync."""
    return sorted(rule.stage_code for rule in rules if "erp" in rule.completion_modes)


async def list_version_rules(db: AsyncSession, version_id: int) -> list[WorkflowStageRule]:
    rows = (await db.execute(
        select(WorkflowStageRule).where(WorkflowStageRule.workflow_version_id == version_id)
    )).scalars().all()
    order = {stage.code: index for index, stage in enumerate(STAGES)}
    return sorted(rows, key=lambda rule: order.get(rule.stage_code, len(order)))


async def _assignee_ids_for_rules(db: AsyncSession, rule_ids: set[int]) -> dict[int, set[int]]:
    if not rule_ids:
        return {}
    rows = (await db.execute(
        select(WorkflowStageRuleAssignee.stage_rule_id, WorkflowStageRuleAssignee.user_id)
        .where(WorkflowStageRuleAssignee.stage_rule_id.in_(rule_ids))
    )).all()
    result: dict[int, set[int]] = {}
    for rule_id, user_id in rows:
        result.setdefault(rule_id, set()).add(user_id)
    return result


async def list_version_rule_inputs(db: AsyncSession, version_id: int) -> list[StageRuleInput]:
    rules = await list_version_rules(db, version_id)
    assignee_map = await _assignee_ids_for_rules(db, {rule.id for rule in rules})
    return [StageRuleInput.from_model(rule, assignee_map.get(rule.id, set())) for rule in rules]


async def ensure_initial_published_version(db: AsyncSession, admin: User) -> WorkflowConfigVersion:
    existing = (await db.execute(
        select(WorkflowConfigVersion).where(WorkflowConfigVersion.version_no == 1)
    )).scalar_one_or_none()
    if existing is not None:
        return existing

    version = WorkflowConfigVersion(
        version_no=1,
        status="published",
        created_by=admin.id,
        published_by=admin.id,
        published_at=datetime.now(timezone.utc).replace(tzinfo=None),
    )
    db.add(version)
    await db.flush()
    await _replace_rules(db, version, [_default_rule(stage, admin.id) for stage in STAGES])
    return version


async def get_published_version(db: AsyncSession) -> WorkflowConfigVersion:
    version = (await db.execute(
        select(WorkflowConfigVersion)
        .where(WorkflowConfigVersion.status == "published")
        .order_by(WorkflowConfigVersion.version_no.desc())
    )).scalars().first()
    if version is None:
        raise LookupError("尚未发布流程版本")
    return version


async def get_or_create_draft(db: AsyncSession, admin: User) -> WorkflowConfigVersion:
    draft = (await db.execute(
        select(WorkflowConfigVersion)
        .where(WorkflowConfigVersion.status == "draft")
        .order_by(WorkflowConfigVersion.version_no.desc())
    )).scalars().first()
    if draft is not None:
        return draft

    try:
        published = await get_published_version(db)
    except LookupError:
        published = await ensure_initial_published_version(db, admin)

    max_version = await db.scalar(select(func.max(WorkflowConfigVersion.version_no)))
    draft = WorkflowConfigVersion(
        version_no=(max_version or 0) + 1,
        status="draft",
        created_by=admin.id,
    )
    db.add(draft)
    await db.flush()
    # MySQL has no INSERT..RETURNING: refresh so server defaults (created_at)
    # are loaded eagerly instead of triggering a lazy IO on attribute access.
    await db.refresh(draft)
    rules = await list_version_rule_inputs(db, published.id)
    await _replace_rules(
        db,
        draft,
        rules,
    )
    return draft


async def replace_draft_rules(
    db: AsyncSession,
    draft: WorkflowConfigVersion,
    rules: list[StageRuleInput],
) -> None:
    if draft.status != "draft":
        raise ValueError("只能修改流程草稿")
    _validate_rule_directory(rules)
    await _replace_rules(db, draft, rules)


async def _replace_rules(db: AsyncSession, version: WorkflowConfigVersion, rules: list[StageRuleInput]) -> None:
    current = await list_version_rules(db, version.id)
    current_ids = [rule.id for rule in current]
    if current_ids:
        await db.execute(delete(WorkflowStageRuleAssignee).where(WorkflowStageRuleAssignee.stage_rule_id.in_(current_ids)))
    await db.execute(delete(WorkflowStageRule).where(WorkflowStageRule.workflow_version_id == version.id))
    await db.flush()

    created: list[tuple[WorkflowStageRule, StageRuleInput]] = []
    for item in rules:
        rule = WorkflowStageRule(
            workflow_version_id=version.id,
            stage_code=item.stage_code,
            enabled=item.enabled,
            completion_modes=_serialize_set(item.completion_modes),
            file_policy=item.file_policy,
            requires_project_no=item.requires_project_no,
            complete_targets_json=_serialize_set(item.complete_targets),
            reject_targets_json=_serialize_set(item.reject_targets),
            special_targets_json=_serialize_targets(item.special_targets),
            reminder_recipients_json=_serialize_set(item.reminder_recipients),
        )
        db.add(rule)
        created.append((rule, item))
    await db.flush()
    for rule, item in created:
        db.add_all(
            WorkflowStageRuleAssignee(stage_rule_id=rule.id, user_id=user_id)
            for user_id in item.assignee_user_ids
        )
    await db.flush()


def _validate_rule_directory(rules: list[StageRuleInput]) -> None:
    catalogue = {stage.code for stage in STAGES}
    provided = {rule.stage_code for rule in rules}
    if len(provided) != len(rules) or provided != catalogue:
        raise ValueError("规则必须覆盖且仅覆盖现有固定节点")
    for rule in rules:
        if not rule.completion_modes <= {"manual", "erp", "auto"} or not rule.completion_modes:
            raise ValueError(f"节点 {rule.stage_code} 的完成方式无效")
        if rule.file_policy not in {"none", "view", "upload", "edit"}:
            raise ValueError(f"节点 {rule.stage_code} 的文件权限无效")
        targets = rule.complete_targets | rule.reject_targets | set().union(*rule.special_targets.values()) if rule.special_targets else rule.complete_targets | rule.reject_targets
        if not targets <= catalogue:
            raise ValueError(f"节点 {rule.stage_code} 的目标节点无效")


async def publish_draft(db: AsyncSession, draft: WorkflowConfigVersion, admin: User) -> WorkflowConfigVersion:
    if draft.status != "draft":
        raise ValueError("只能发布流程草稿")
    inputs = await list_version_rule_inputs(db, draft.id)
    _validate_publishable_rules(inputs)

    current = (await db.execute(
        select(WorkflowConfigVersion).where(WorkflowConfigVersion.status == "published")
    )).scalars().all()
    for version in current:
        version.status = "archived"
    draft.status = "published"
    draft.published_by = admin.id
    draft.published_at = datetime.now(timezone.utc).replace(tzinfo=None)
    await db.flush()
    return draft


def _validate_publishable_rules(rules: list[StageRuleInput]) -> None:
    _validate_rule_directory(rules)
    by_code = {rule.stage_code: rule for rule in rules}
    enabled = {rule.stage_code for rule in rules if rule.enabled}
    for rule in rules:
        if not rule.enabled:
            continue
        if rule.stage_code in rule.complete_targets | rule.reject_targets | set().union(*rule.special_targets.values()):
            raise ValueError("目标节点不能为自身")
        if rule.stage_code != "case_closed" and not rule.completion_modes:
            raise ValueError(f"节点 {rule.stage_code} 必须配置完成方式")
        if "manual" in rule.completion_modes and not rule.assignee_user_ids:
            raise ValueError(f"人工节点 {rule.stage_code} 必须配置处理人")
        targets = rule.complete_targets | rule.reject_targets | set().union(*rule.special_targets.values())
        if not targets <= enabled:
            raise ValueError(f"节点 {rule.stage_code} 的目标必须启用")

    reachable = {"inquiry_start"} if "inquiry_start" in enabled else set()
    changed = True
    while changed:
        changed = False
        for code in list(reachable):
            rule = by_code[code]
            targets = rule.complete_targets | set().union(*rule.special_targets.values())
            for target in targets:
                if target in enabled and target not in reachable:
                    reachable.add(target)
                    changed = True
    if enabled - reachable:
        raise ValueError("存在不可达的启用节点")


async def get_order_stage_rule(db: AsyncSession, order: Order) -> RuntimeStageRule:
    version_id = order.workflow_version_id
    if version_id is None:
        version_id = (await get_published_version(db)).id
    rule = (await db.execute(
        select(WorkflowStageRule).where(
            WorkflowStageRule.workflow_version_id == version_id,
            WorkflowStageRule.stage_code == order.current_stage_code,
        )
    )).scalar_one_or_none()
    if rule is None or get_stage(order.current_stage_code) is None:
        raise LookupError("当前订单节点未配置流程规则")
    assignee_rows = (await db.execute(
        select(WorkflowStageRuleAssignee.user_id)
        .join(User, User.id == WorkflowStageRuleAssignee.user_id)
        .where(WorkflowStageRuleAssignee.stage_rule_id == rule.id, User.is_active.is_(True))
    )).scalars().all()
    parsed = StageRuleInput.from_model(rule, set(assignee_rows))
    return RuntimeStageRule(
        workflow_version_id=version_id,
        stage_code=rule.stage_code,
        enabled=rule.enabled,
        completion_modes=parsed.completion_modes,
        file_policy=parsed.file_policy,
        requires_project_no=parsed.requires_project_no,
        complete_targets=parsed.complete_targets,
        reject_targets=parsed.reject_targets,
        special_targets=parsed.special_targets,
        reminder_recipients=parsed.reminder_recipients,
        assignee_user_ids=parsed.assignee_user_ids,
    )
