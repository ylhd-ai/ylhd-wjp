"""Business logic for contact synchronization and personnel handover."""
from __future__ import annotations

import json
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.auth.service import hash_password
from app.workflow.config_models import WorkflowStageRule, WorkflowStageRuleAssignee
from app.workflow.inquiry_stages import get_stage
from app.wecom.models import WeComEventLog, WeComUserLeaderRelation


@dataclass(frozen=True)
class SyncResult:
    total: int
    created: int
    updated: int
    disabled: int
    synced_at: datetime


@dataclass(frozen=True)
class HandoverGap:
    stage_code: str
    stage_name: str
    assignee_user_ids: list[int]
    inactive_assignees: list[str]


def _department_id(payload: dict[str, Any]) -> int | None:
    departments = payload.get("department") or []
    if not departments:
        return None
    try:
        return int(departments[0])
    except (TypeError, ValueError):
        return None


async def sync_users(db: AsyncSession, external_users: list[dict[str, Any]], *, now: datetime | None = None, full_sync: bool = True) -> SyncResult:
    now = now or datetime.now(UTC).replace(tzinfo=None)
    if full_sync and not external_users:
        # An empty response can be caused by a temporary API/permission issue;
        # never turn that into a mass deactivation of the local directory.
        return SyncResult(total=0, created=0, updated=0, disabled=0, synced_at=now)
    active_ids: set[str] = set()
    created = updated = 0
    for payload in external_users:
        userid = str(payload.get("userid") or "").strip()
        if not userid:
            continue
        active_ids.add(userid)
        user = await db.scalar(select(User).where(User.wecom_userid == userid).with_for_update())
        if user is None:
            user = User(
                wecom_userid=userid,
                display_name=str(payload.get("name") or userid),
                password_hash=hash_password(secrets.token_urlsafe(24)),
                role="user",
                is_active=True,
                wecom_status=1,
            )
            db.add(user)
            created += 1
        else:
            was_departed = user.wecom_status == 0
            user.display_name = str(payload.get("name") or user.display_name or userid)
            if was_departed:
                user.is_active = True
            user.wecom_status = 1
            updated += 1
        user.department_id = _department_id(payload)
        user.wecom_synced_at = now

    users_by_wecom_id = {
        user.wecom_userid: user
        for user in (await db.execute(select(User))).scalars().all()
    }
    for payload in external_users:
        userid = str(payload.get("userid") or "").strip()
        employee = users_by_wecom_id.get(userid)
        if employee is None:
            continue
        leader_flags = payload.get("is_leader_in_dept") or []
        employee.is_leader_in_dept = (
            any(bool(flag) for flag in leader_flags)
            if isinstance(leader_flags, list)
            else bool(leader_flags)
        )
        leader_ids = {
            str(leader_id).strip()
            for leader_id in (payload.get("direct_leader") or [])
            if str(leader_id).strip()
        }
        existing_rows = (await db.execute(
            select(WeComUserLeaderRelation).where(
                WeComUserLeaderRelation.employee_user_id == employee.id,
            )
        )).scalars().all()
        existing_by_wecom_id = {row.leader_wecom_userid: row for row in existing_rows}
        for row in existing_rows:
            row.is_active = False
            row.synced_at = now
        for leader_id in leader_ids:
            row = existing_by_wecom_id.get(leader_id)
            if row is None:
                row = WeComUserLeaderRelation(
                    employee_user_id=employee.id,
                    leader_wecom_userid=leader_id,
                )
                db.add(row)
            leader = users_by_wecom_id.get(leader_id)
            row.leader_user_id = leader.id if leader else None
            row.is_active = True
            row.synced_at = now

    disabled = 0
    if full_sync:
        current_users = (await db.execute(select(User).where(User.role != "developer_admin", User.wecom_status == 1))).scalars().all()
        for user in current_users:
            if user.wecom_userid in active_ids:
                continue
            user.wecom_status = 0
            user.is_active = False
            user.active_session_id = None
            user.active_session_expires_at = None
            user.active_session_last_seen_at = None
            user.wecom_synced_at = now
            disabled += 1
    await db.flush()
    return SyncResult(total=len(active_ids), created=created, updated=updated, disabled=disabled, synced_at=now)


async def mark_departed(db: AsyncSession, userid: str, *, now: datetime | None = None) -> bool:
    user = await db.scalar(select(User).where(User.wecom_userid == userid).with_for_update())
    if user is None:
        return False
    user.wecom_status = 0
    user.is_active = False
    user.wecom_synced_at = now or datetime.now(UTC).replace(tzinfo=None)
    user.active_session_id = None
    user.active_session_expires_at = None
    user.active_session_last_seen_at = None
    await db.flush()
    return True


async def record_event(db: AsyncSession, *, event_id: str, event_type: str, payload: dict[str, Any], userid: str | None = None) -> bool:
    existing = await db.scalar(select(WeComEventLog).where(WeComEventLog.event_id == event_id))
    if existing is not None:
        return False
    db.add(WeComEventLog(
        event_id=event_id,
        event_type=event_type,
        userid=userid,
        payload_json=json.dumps(payload, ensure_ascii=False, default=str),
        status="received",
    ))
    await db.flush()
    return True


async def update_event_status(db: AsyncSession, event_id: str, *, status: str, error_message: str | None = None) -> None:
    event = await db.scalar(select(WeComEventLog).where(WeComEventLog.event_id == event_id))
    if event is None:
        return
    event.status = status
    event.error_message = error_message
    event.processed_at = datetime.now(UTC).replace(tzinfo=None)
    await db.flush()


async def get_handover_gaps(db: AsyncSession) -> list[HandoverGap]:
    rules = (await db.execute(select(WorkflowStageRule).where(WorkflowStageRule.enabled.is_(True)))).scalars().all()
    gaps: list[HandoverGap] = []
    for rule in rules:
        try:
            modes = set(json.loads(rule.completion_modes or "[]"))
        except json.JSONDecodeError:
            modes = set((rule.completion_modes or "").split(","))
        if "manual" not in modes:
            continue
        assignments = (await db.execute(
            select(WorkflowStageRuleAssignee.user_id, User.display_name, User.is_active, User.wecom_status)
            .join(User, User.id == WorkflowStageRuleAssignee.user_id)
            .where(WorkflowStageRuleAssignee.stage_rule_id == rule.id)
        )).all()
        active = [row for row in assignments if row.is_active and row.wecom_status == 1]
        if active:
            continue
        stage = get_stage(rule.stage_code)
        gaps.append(HandoverGap(
            stage_code=rule.stage_code,
            stage_name=stage.label if stage else rule.stage_code,
            assignee_user_ids=[int(row.user_id) for row in assignments],
            inactive_assignees=[str(row.display_name) for row in assignments],
        ))
    return gaps


async def add_handover_assignee(db: AsyncSession, *, stage_code: str, user_id: int) -> None:
    rule = await db.scalar(select(WorkflowStageRule).where(WorkflowStageRule.stage_code == stage_code))
    if rule is None:
        raise LookupError("流程节点不存在")
    user = await db.get(User, user_id)
    if user is None or not user.is_active or user.wecom_status != 1:
        raise ValueError("接任处理人必须是企微在职且已启用人员")
    existing = await db.scalar(select(WorkflowStageRuleAssignee).where(
        WorkflowStageRuleAssignee.stage_rule_id == rule.id,
        WorkflowStageRuleAssignee.user_id == user_id,
    ))
    if existing is None:
        db.add(WorkflowStageRuleAssignee(stage_rule_id=rule.id, user_id=user_id))
    await db.flush()
