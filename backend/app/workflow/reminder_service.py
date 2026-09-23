"""Evaluate independent stage SLA rules and queue durable reminders.

This module intentionally only creates notification outbox rows.  It does not
call the WeCom client or start an outbox delivery processor.
"""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.db.session import async_session
from app.notifications.outbox import enqueue_stage_sla_reminder
from app.orders.models import Order
from app.workflow.config_models import (
    StageReminderLog,
    StageSlaRule,
    WorkflowStageRule,
    WorkflowStageRuleAssignee,
)
from app.workflow.calendar_models import StageSlaSnapshot
from app.workflow.calendar_service import CalendarSnapshot, add_working_minutes, load_calendar_snapshot

logger = logging.getLogger(__name__)
TERMINAL_ORDER_STATUSES = {"completed", "terminated", "cancelled", "rejected", "paused"}


def _json_values(value: str | None) -> set[str]:
    if not value:
        return set()
    try:
        payload = json.loads(value)
    except json.JSONDecodeError:
        return set()
    return {str(item) for item in payload} if isinstance(payload, list) else set()


def _schedule_reminders(entered_at: datetime, rule: StageSlaRule, now: datetime, calendar: CalendarSnapshot | None = None, deadline: datetime | None = None, first_at: datetime | None = None) -> list[tuple[str, datetime]]:
    """Return due reminder keys using natural or effective working minutes."""
    schedules: list[tuple[str, datetime]] = []
    if deadline is None:
        deadline = add_working_minutes(entered_at, rule.limit_minutes, calendar) if rule.calendar_mode == "working_day" and calendar else entered_at + timedelta(minutes=rule.limit_minutes)
    if rule.first_remind_minutes is not None and rule.first_remind_minutes < rule.limit_minutes:
        if first_at is None:
            first_at = add_working_minutes(entered_at, rule.first_remind_minutes, calendar) if rule.calendar_mode == "working_day" and calendar else entered_at + timedelta(minutes=rule.first_remind_minutes)
        if first_at <= now:
            schedules.append(("due", first_at))
    if deadline > now:
        return schedules
    schedules.append(("overdue", deadline))
    if not rule.overdue_repeat_minutes:
        return schedules
    repeat_at = add_working_minutes(deadline, rule.overdue_repeat_minutes, calendar) if rule.calendar_mode == "working_day" and calendar else deadline + timedelta(minutes=rule.overdue_repeat_minutes)
    while repeat_at <= now:
        schedules.append(("overdue", repeat_at))
        repeat_at = add_working_minutes(repeat_at, rule.overdue_repeat_minutes, calendar) if rule.calendar_mode == "working_day" and calendar else repeat_at + timedelta(minutes=rule.overdue_repeat_minutes)
    return schedules


async def _get_or_create_snapshot(db: AsyncSession, order: Order, rule: StageSlaRule, entered_at: datetime) -> tuple[StageSlaSnapshot, CalendarSnapshot | None]:
    existing = await db.scalar(select(StageSlaSnapshot).where(StageSlaSnapshot.order_id == order.id, StageSlaSnapshot.stage_code == order.current_stage_code, StageSlaSnapshot.entered_at == entered_at))
    if existing is not None:
        calendar = await load_calendar_snapshot(db, existing.calendar_id) if existing.calendar_mode == "working_day" else None
        return existing, calendar
    calendar = await load_calendar_snapshot(db, rule.calendar_id) if rule.calendar_mode == "working_day" else None
    deadline = add_working_minutes(entered_at, rule.limit_minutes, calendar) if rule.calendar_mode == "working_day" and calendar else entered_at + timedelta(minutes=rule.limit_minutes)
    first_at = None
    if rule.first_remind_minutes is not None and rule.first_remind_minutes < rule.limit_minutes:
        first_at = add_working_minutes(entered_at, rule.first_remind_minutes, calendar) if rule.calendar_mode == "working_day" and calendar else entered_at + timedelta(minutes=rule.first_remind_minutes)
    snapshot = StageSlaSnapshot(order_id=order.id, stage_code=order.current_stage_code, entered_at=entered_at, limit_minutes=rule.limit_minutes, calendar_mode=rule.calendar_mode, calendar_id=calendar.calendar_id if calendar else None, calendar_version=calendar.version if calendar else None, deadline_at=deadline, first_remind_at=first_at, overdue_repeat_minutes=rule.overdue_repeat_minutes, recipient_types_json=rule.recipient_types_json)
    db.add(snapshot)
    await db.flush()
    return snapshot, calendar


async def _recipient_userids(
    db: AsyncSession,
    order: Order,
    recipient_types: set[str],
) -> list[str]:
    """Resolve the independently configured recipient categories to UserIDs."""
    recipients: set[str] = set()
    if "assignee" in recipient_types:
        rows = await db.execute(
            select(User.wecom_userid)
            .join(WorkflowStageRuleAssignee, WorkflowStageRuleAssignee.user_id == User.id)
            .join(WorkflowStageRule, WorkflowStageRule.id == WorkflowStageRuleAssignee.stage_rule_id)
            .where(
                WorkflowStageRule.stage_code == order.current_stage_code,
                User.is_active.is_(True),
            )
        )
        recipients.update(rows.scalars().all())
    if "creator" in recipient_types and order.created_by is not None:
        creator = await db.get(User, order.created_by)
        if creator and creator.is_active:
            recipients.add(creator.wecom_userid)
    if "admin" in recipient_types:
        rows = await db.execute(
            select(User.wecom_userid).where(User.role == "admin", User.is_active.is_(True))
        )
        recipients.update(rows.scalars().all())
    return sorted(recipient for recipient in recipients if recipient)


async def _assignee_userids(db: AsyncSession, stage_code: str) -> list[int]:
    rows = await db.execute(
        select(WorkflowStageRuleAssignee.user_id)
        .join(WorkflowStageRule, WorkflowStageRule.id == WorkflowStageRuleAssignee.stage_rule_id)
        .where(WorkflowStageRule.stage_code == stage_code)
    )
    return sorted(set(rows.scalars().all()))


async def _already_recorded(
    db: AsyncSession,
    order_id: int,
    stage_code: str,
    reminder_type: str,
    trigger_at: datetime,
) -> bool:
    result = await db.execute(
        select(StageReminderLog.id).where(
            StageReminderLog.order_id == order_id,
            StageReminderLog.stage_code == stage_code,
            StageReminderLog.reminder_type == reminder_type,
            StageReminderLog.trigger_at == trigger_at,
        )
    )
    return result.scalar_one_or_none() is not None


async def scan_stage_sla_reminders(
    db: AsyncSession,
    now: datetime | None = None,
) -> list[StageReminderLog]:
    """Queue all currently due SLA reminders for incomplete orders.

    A snapshot is created when an order enters a stage, so later policy edits do not rewrite its deadline.
    """
    current_time = (now or datetime.utcnow()).replace(tzinfo=None)
    sla_rules = (await db.execute(select(StageSlaRule))).scalars().all()
    rules_by_stage = {rule.stage_code: rule for rule in sla_rules}
    if not rules_by_stage:
        return []

    orders = (await db.execute(
        select(Order).where(
            Order.current_stage_code.in_(rules_by_stage),
            Order.current_stage_entered_at.is_not(None),
            Order.status.notin_(TERMINAL_ORDER_STATUSES),
        )
    )).scalars().all()
    created: list[StageReminderLog] = []
    for order in orders:
        sla_rule = rules_by_stage[order.current_stage_code]
        recipients = await _recipient_userids(
            db, order, _json_values(sla_rule.recipient_types_json)
        )
        if not recipients:
            continue
        entered_at = order.current_stage_entered_at.replace(tzinfo=None)
        snapshot, calendar = await _get_or_create_snapshot(db, order, sla_rule, entered_at)
        deadline = snapshot.deadline_at
        assignee_user_ids = await _assignee_userids(db, order.current_stage_code)
        for reminder_type, trigger_at in _schedule_reminders(entered_at, sla_rule, current_time, calendar, snapshot.deadline_at, snapshot.first_remind_at):
            if await _already_recorded(
                db, order.id, order.current_stage_code, reminder_type, trigger_at
            ):
                continue
            wait_minutes = max(0, int((current_time - entered_at).total_seconds() // 60))
            try:
                async with db.begin_nested():
                    outbox_record = await enqueue_stage_sla_reminder(
                        db,
                        order,
                        recipients,
                        order.current_stage_code,
                        reminder_type,
                        wait_minutes,
                    )
                    reminder_log = StageReminderLog(
                        order_id=order.id,
                        stage_code=order.current_stage_code,
                        reminder_type=reminder_type,
                        trigger_at=trigger_at,
                        deadline_at=deadline,
                        assignee_user_ids_json=json.dumps(assignee_user_ids),
                        recipients_json=json.dumps(recipients, ensure_ascii=False),
                        outbox_id=outbox_record.id,
                    )
                    db.add(reminder_log)
                    await db.flush()
            except IntegrityError:
                # Another scheduler instance stored the same durable key first.
                continue
            created.append(reminder_log)
    return created


async def run_stage_sla_reminder_loop(interval_seconds: int = 60) -> None:
    """Continuously evaluate SLA rules; this loop never sends external messages."""
    while True:
        try:
            async with async_session() as db:
                await scan_stage_sla_reminders(db)
                await db.commit()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Stage SLA reminder scan failed")
        await asyncio.sleep(interval_seconds)
