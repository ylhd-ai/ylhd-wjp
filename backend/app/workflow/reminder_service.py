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
from app.orders.models import Order, OrderHistory
from app.workflow.config_models import (
    StageReminderLog,
    StageSlaRule,
    WorkflowStageRule,
    WorkflowStageRuleAssignee,
)
from app.wecom.models import WeComUserLeaderRelation
from app.workflow.calendar_models import StageSlaSnapshot
from app.workflow.calendar_service import (
    CalendarSnapshot,
    add_working_minutes,
    from_calendar_time,
    load_calendar_snapshot,
    to_calendar_time,
    working_minutes_between,
)

logger = logging.getLogger(__name__)
TERMINAL_ORDER_STATUSES = {"completed", "terminated", "cancelled", "rejected", "paused"}
TERMINAL_STATUS_LABELS = {
    "completed": "已完成",
    "terminated": "已终止",
    "cancelled": "已取消",
    "rejected": "已驳回",
    "paused": "已暂停",
}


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
    use_working_calendar = rule.calendar_mode == "working_day" and calendar is not None
    if use_working_calendar:
        schedule_entered_at = to_calendar_time(entered_at, calendar)
        schedule_now = to_calendar_time(now, calendar)
        schedule_deadline = (
            to_calendar_time(deadline, calendar)
            if deadline is not None
            else add_working_minutes(schedule_entered_at, rule.limit_minutes, calendar)
        )
        schedule_first_at = (
            to_calendar_time(first_at, calendar)
            if first_at is not None
            else None
        )

        def persist_time(value: datetime) -> datetime:
            return from_calendar_time(value, calendar)
    else:
        schedule_entered_at = entered_at
        schedule_now = now
        schedule_deadline = deadline or (entered_at + timedelta(minutes=rule.limit_minutes))
        schedule_first_at = first_at

        def persist_time(value: datetime) -> datetime:
            return value

    if rule.first_remind_minutes is not None and rule.first_remind_minutes < rule.limit_minutes:
        if schedule_first_at is None:
            schedule_first_at = (
                add_working_minutes(schedule_entered_at, rule.first_remind_minutes, calendar)
                if use_working_calendar
                else schedule_entered_at + timedelta(minutes=rule.first_remind_minutes)
            )
        if schedule_first_at <= schedule_now:
            schedules.append(("due", persist_time(schedule_first_at)))
    if schedule_deadline > schedule_now:
        return schedules
    schedules.append(("overdue", persist_time(schedule_deadline)))
    if not rule.overdue_repeat_minutes:
        return schedules
    repeat_at = (
        add_working_minutes(schedule_deadline, rule.overdue_repeat_minutes, calendar)
        if use_working_calendar
        else schedule_deadline + timedelta(minutes=rule.overdue_repeat_minutes)
    )
    while repeat_at <= schedule_now:
        schedules.append(("overdue", persist_time(repeat_at)))
        repeat_at = (
            add_working_minutes(repeat_at, rule.overdue_repeat_minutes, calendar)
            if use_working_calendar
            else repeat_at + timedelta(minutes=rule.overdue_repeat_minutes)
        )
    return schedules


async def get_or_create_stage_sla_snapshot(db: AsyncSession, order: Order, rule: StageSlaRule, entered_at: datetime) -> tuple[StageSlaSnapshot, CalendarSnapshot | None]:
    existing = await db.scalar(select(StageSlaSnapshot).where(StageSlaSnapshot.order_id == order.id, StageSlaSnapshot.stage_code == order.current_stage_code, StageSlaSnapshot.entered_at == entered_at))
    if existing is not None:
        calendar = await load_calendar_snapshot(db, existing.calendar_id) if existing.calendar_mode == "working_day" else None
        return existing, calendar
    calendar = await load_calendar_snapshot(db, rule.calendar_id) if rule.calendar_mode == "working_day" else None
    if rule.calendar_mode == "working_day" and calendar:
        entered_at_local = to_calendar_time(entered_at, calendar)
        deadline = from_calendar_time(add_working_minutes(entered_at_local, rule.limit_minutes, calendar), calendar)
    else:
        deadline = entered_at + timedelta(minutes=rule.limit_minutes)
    first_at = None
    if rule.first_remind_minutes is not None and rule.first_remind_minutes < rule.limit_minutes:
        if rule.calendar_mode == "working_day" and calendar:
            entered_at_local = to_calendar_time(entered_at, calendar)
            first_at = from_calendar_time(add_working_minutes(entered_at_local, rule.first_remind_minutes, calendar), calendar)
        else:
            first_at = entered_at + timedelta(minutes=rule.first_remind_minutes)
    snapshot = StageSlaSnapshot(
        order_id=order.id,
        stage_code=order.current_stage_code,
        entered_at=entered_at,
        limit_minutes=rule.limit_minutes,
        calendar_mode=rule.calendar_mode,
        calendar_id=calendar.calendar_id if calendar else None,
        calendar_version=calendar.version if calendar else None,
        deadline_at=deadline,
        first_remind_at=first_at,
        overdue_repeat_minutes=rule.overdue_repeat_minutes,
        recipient_types_json=rule.recipient_types_json,
        second_escalation_enabled=rule.second_escalation_enabled,
        second_escalation_delay_minutes=rule.second_escalation_delay_minutes,
        second_recipient_mode=rule.second_recipient_mode,
        second_manual_recipient_user_ids_json=rule.second_manual_recipient_user_ids_json,
        third_escalation_enabled=rule.third_escalation_enabled,
        third_escalation_delay_minutes=rule.third_escalation_delay_minutes,
        third_recipient_mode=rule.third_recipient_mode,
        third_manual_recipient_user_ids_json=rule.third_manual_recipient_user_ids_json,
    )
    db.add(snapshot)
    await db.flush()
    return snapshot, calendar


_get_or_create_snapshot = get_or_create_stage_sla_snapshot


async def repair_working_calendar_snapshots(db: AsyncSession) -> int:
    """Recalculate active current-stage snapshots after enabling working calendars."""
    rules_by_stage = {
        rule.stage_code: rule
        for rule in (await db.execute(select(StageSlaRule))).scalars().all()
    }
    rows = (
        await db.execute(
            select(StageSlaSnapshot, Order)
            .join(Order, Order.id == StageSlaSnapshot.order_id)
            .where(
                Order.status.notin_(TERMINAL_ORDER_STATUSES),
                StageSlaSnapshot.calendar_mode.in_(("natural", "working_day")),
                StageSlaSnapshot.stage_code == Order.current_stage_code,
                StageSlaSnapshot.entered_at == Order.current_stage_entered_at,
            )
        )
    ).all()
    calendars: dict[int | None, CalendarSnapshot | None] = {}
    repaired = 0
    for snapshot, _order in rows:
        rule = rules_by_stage.get(snapshot.stage_code)
        if rule is None:
            continue
        snapshot.limit_minutes = rule.limit_minutes
        calendar = None
        if rule.calendar_mode == "working_day":
            calendar_key = rule.calendar_id
            if calendar_key not in calendars:
                calendars[calendar_key] = await load_calendar_snapshot(db, calendar_key)
            calendar = calendars[calendar_key]
            if calendar is None:
                continue
            entered_at_local = to_calendar_time(snapshot.entered_at, calendar)
            snapshot.deadline_at = from_calendar_time(
                add_working_minutes(entered_at_local, rule.limit_minutes, calendar),
                calendar,
            )
            snapshot.first_remind_at = None
            if rule.first_remind_minutes is not None and rule.first_remind_minutes < rule.limit_minutes:
                snapshot.first_remind_at = from_calendar_time(
                    add_working_minutes(entered_at_local, rule.first_remind_minutes, calendar),
                    calendar,
                )
        else:
            snapshot.deadline_at = snapshot.entered_at + timedelta(minutes=rule.limit_minutes)
            snapshot.first_remind_at = (
                snapshot.entered_at + timedelta(minutes=rule.first_remind_minutes)
                if rule.first_remind_minutes is not None and rule.first_remind_minutes < rule.limit_minutes
                else None
            )
        snapshot.calendar_mode = rule.calendar_mode
        snapshot.calendar_id = calendar.calendar_id if calendar else None
        snapshot.calendar_version = calendar.version if calendar else None
        snapshot.overdue_repeat_minutes = rule.overdue_repeat_minutes
        snapshot.recipient_types_json = rule.recipient_types_json
        snapshot.second_escalation_enabled = rule.second_escalation_enabled
        snapshot.second_escalation_delay_minutes = rule.second_escalation_delay_minutes
        snapshot.second_recipient_mode = rule.second_recipient_mode
        snapshot.second_manual_recipient_user_ids_json = rule.second_manual_recipient_user_ids_json
        snapshot.third_escalation_enabled = rule.third_escalation_enabled
        snapshot.third_escalation_delay_minutes = rule.third_escalation_delay_minutes
        snapshot.third_recipient_mode = rule.third_recipient_mode
        snapshot.third_manual_recipient_user_ids_json = rule.third_manual_recipient_user_ids_json
        repaired += 1
    if repaired:
        await db.flush()
    return repaired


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


async def resolve_escalation_recipients(
    db: AsyncSession,
    *,
    start_user_ids: set[int],
    depth: int,
    excluded_userids: set[str] | None = None,
) -> list[str]:
    frontier = set(start_user_ids)
    visited = set(start_user_ids)
    for _ in range(depth):
        rows = await db.execute(
            select(WeComUserLeaderRelation.leader_user_id).where(
                WeComUserLeaderRelation.employee_user_id.in_(frontier),
                WeComUserLeaderRelation.is_active.is_(True),
                WeComUserLeaderRelation.leader_user_id.is_not(None),
            )
        )
        frontier = {
            user_id for user_id in rows.scalars()
            if user_id is not None and user_id not in visited
        }
        visited.update(frontier)
    if not frontier:
        return []
    rows = await db.execute(
        select(User.wecom_userid).where(
            User.id.in_(frontier),
            User.is_active.is_(True),
            User.wecom_status == 1,
        )
    )
    excluded = excluded_userids or set()
    return sorted({userid for userid in rows.scalars() if userid and userid not in excluded})


def _manual_user_ids(value: str | None) -> set[int]:
    try:
        payload = json.loads(value or "[]")
    except json.JSONDecodeError:
        return set()
    if not isinstance(payload, list):
        return set()
    return {int(item) for item in payload if str(item).isdigit()}


async def _escalation_recipients(
    db: AsyncSession,
    *,
    assignee_user_ids: set[int],
    mode: str,
    manual_user_ids_json: str,
    depth: int,
    excluded_userids: set[str],
) -> tuple[list[str], str, str | None]:
    if mode == "manual":
        user_ids = _manual_user_ids(manual_user_ids_json)
        if not user_ids:
            return [], "manual", "未配置手动提醒人"
        rows = await db.execute(
            select(User.wecom_userid).where(
                User.id.in_(user_ids),
                User.is_active.is_(True),
                User.wecom_status == 1,
            )
        )
        recipients = sorted({userid for userid in rows.scalars() if userid and userid not in excluded_userids})
        return recipients, "manual", None if recipients else "无可用手动提醒人"
    if mode != "wecom_leader":
        return [], mode or "unknown", "提醒人来源无效"
    recipients = await resolve_escalation_recipients(
        db,
        start_user_ids=assignee_user_ids,
        depth=depth,
        excluded_userids=excluded_userids,
    )
    return recipients, "wecom_leader", None if recipients else "无可用企微上级"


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


def resolve_reminder_status(
    log: StageReminderLog,
    order: Order,
    histories: list[OrderHistory],
    *,
    now: datetime | None = None,
) -> tuple[str, datetime | None]:
    """Resolve the workflow state represented by a retained reminder log."""
    current_time = (now or datetime.utcnow()).replace(tzinfo=None)
    transitions = sorted(
        (
            history
            for history in histories
            if history.from_stage_code == log.stage_code
            and history.created_at is not None
            and history.created_at >= log.trigger_at
        ),
        key=lambda history: (history.created_at, history.id or 0),
    )
    completed = next(
        (
            history
            for history in transitions
            if history.action != "stage_reject"
            and history.to_stage_code
            and history.to_stage_code != history.from_stage_code
        ),
        None,
    )
    if completed is not None:
        return "已完成", completed.created_at

    if any(history.action == "stage_reject" for history in transitions):
        return "已驳回", None

    if order.status in TERMINAL_STATUS_LABELS:
        return TERMINAL_STATUS_LABELS[order.status], None
    if order.current_stage_code != log.stage_code:
        return "已流转", None

    deadline = log.deadline_at or log.trigger_at
    return ("逾期未完成" if deadline <= current_time else "处理中"), None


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
            if calendar is not None and sla_rule.calendar_mode == "working_day":
                wait_minutes = working_minutes_between(
                    to_calendar_time(entered_at, calendar),
                    to_calendar_time(current_time, calendar),
                    calendar,
                )
            else:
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
        escalation_specs = (
            (
                2,
                "overdue_escalation_2",
                snapshot.second_escalation_enabled,
                snapshot.second_escalation_delay_minutes,
                snapshot.second_recipient_mode,
                snapshot.second_manual_recipient_user_ids_json,
                1,
            ),
            (
                3,
                "overdue_escalation_3",
                snapshot.third_escalation_enabled,
                snapshot.third_escalation_delay_minutes,
                snapshot.third_recipient_mode,
                snapshot.third_manual_recipient_user_ids_json,
                2,
            ),
        )
        prior_recipients = set(recipients)
        for level, reminder_type, enabled, delay, mode, manual_ids_json, depth in escalation_specs:
            if not enabled:
                continue
            delay_minutes = snapshot.second_escalation_delay_minutes
            if level == 3:
                delay_minutes += snapshot.third_escalation_delay_minutes
            if calendar is not None and sla_rule.calendar_mode == "working_day":
                trigger_at = from_calendar_time(
                    add_working_minutes(
                        to_calendar_time(snapshot.deadline_at, calendar),
                        delay_minutes,
                        calendar,
                    ),
                    calendar,
                )
            else:
                trigger_at = snapshot.deadline_at + timedelta(minutes=delay_minutes)
            if trigger_at > current_time or await _already_recorded(
                db, order.id, order.current_stage_code, reminder_type, trigger_at,
            ):
                continue
            escalation_recipients, recipient_source, skip_reason = await _escalation_recipients(
                db,
                assignee_user_ids=set(assignee_user_ids),
                mode=mode,
                manual_user_ids_json=manual_ids_json,
                depth=depth,
                excluded_userids=prior_recipients,
            )
            try:
                async with db.begin_nested():
                    outbox_record = None
                    if escalation_recipients:
                        if calendar is not None and sla_rule.calendar_mode == "working_day":
                            wait_minutes = working_minutes_between(
                                to_calendar_time(entered_at, calendar),
                                to_calendar_time(current_time, calendar),
                                calendar,
                            )
                        else:
                            wait_minutes = max(0, int((current_time - entered_at).total_seconds() // 60))
                        outbox_record = await enqueue_stage_sla_reminder(
                            db,
                            order,
                            escalation_recipients,
                            order.current_stage_code,
                            reminder_type,
                            wait_minutes,
                        )
                    reminder_log = StageReminderLog(
                        order_id=order.id,
                        stage_code=order.current_stage_code,
                        reminder_type=reminder_type,
                        escalation_level=level,
                        trigger_at=trigger_at,
                        deadline_at=deadline,
                        assignee_user_ids_json=json.dumps(assignee_user_ids),
                        recipients_json=json.dumps(escalation_recipients, ensure_ascii=False),
                        recipient_source=recipient_source,
                        skip_reason=skip_reason,
                        outbox_id=outbox_record.id if outbox_record else None,
                    )
                    db.add(reminder_log)
                    await db.flush()
            except IntegrityError:
                continue
            if escalation_recipients:
                prior_recipients.update(escalation_recipients)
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
