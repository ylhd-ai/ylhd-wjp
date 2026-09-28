"""Working-calendar arithmetic used by SLA deadline calculations."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from typing import Iterable
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


Period = tuple[time, time]
PeriodsByWeekday = dict[int, tuple[Period, ...]]

DEFAULT_PERIODS: dict[str, PeriodsByWeekday] = {
    "double_rest": {day: ((time(8), time(12)), (time(13, 30), time(17, 30))) for day in range(5)},
    "single_rest": {day: ((time(8), time(12)), (time(13, 30), time(17, 30))) for day in range(6)},
    "big_small_week": {day: ((time(8), time(12)), (time(13, 30), time(17, 30))) for day in range(6)},
}


@dataclass(frozen=True)
class CalendarSnapshot:
    calendar_id: int | None
    version: int
    timezone: str
    schedule_type: str = "weekly"
    weekly_periods: PeriodsByWeekday = field(default_factory=dict)
    anchor_date: date | None = None
    anchor_is_big_week: bool = True
    exceptions: dict[date, tuple[Period, ...]] = field(default_factory=dict)


def _calendar_zone(snapshot: CalendarSnapshot) -> ZoneInfo:
    return ZoneInfo(snapshot.timezone)


def to_calendar_time(value: datetime, snapshot: CalendarSnapshot) -> datetime:
    """Convert a stored UTC-naive value to the calendar's local naive time."""
    aware_value = value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    return aware_value.astimezone(_calendar_zone(snapshot)).replace(tzinfo=None)


def from_calendar_time(value: datetime, snapshot: CalendarSnapshot) -> datetime:
    """Convert a calendar-local naive value to the stored UTC-naive time."""
    zone = _calendar_zone(snapshot)
    aware_value = value if value.tzinfo is not None else value.replace(tzinfo=zone)
    return aware_value.astimezone(timezone.utc).replace(tzinfo=None)


def validate_periods(periods: PeriodsByWeekday) -> None:
    for weekday, values in periods.items():
        if weekday not in range(7):
            raise ValueError("星期必须是 0 到 6")
        previous_end: time | None = None
        for start, end in values:
            if start >= end or (previous_end is not None and start < previous_end):
                raise ValueError("工作时段必须按时间顺序且不能重叠")
            previous_end = end


def _monday(value: date) -> date:
    return value - timedelta(days=value.weekday())


def _is_big_week(day: date, snapshot: CalendarSnapshot) -> bool:
    if snapshot.schedule_type != "big_small_week" or snapshot.anchor_date is None:
        return True
    week_delta = (_monday(day) - _monday(snapshot.anchor_date)).days // 7
    return snapshot.anchor_is_big_week if week_delta % 2 == 0 else not snapshot.anchor_is_big_week


def periods_for_date(day: date, snapshot: CalendarSnapshot) -> tuple[Period, ...]:
    if day in snapshot.exceptions:
        return snapshot.exceptions[day]
    if snapshot.schedule_type == "big_small_week" and day.weekday() == 5 and not _is_big_week(day, snapshot):
        return ()
    return snapshot.weekly_periods.get(day.weekday(), ())


def _intervals_between(start: datetime, end: datetime, snapshot: CalendarSnapshot) -> Iterable[tuple[datetime, datetime]]:
    if end <= start:
        return
    day = start.date()
    last_day = end.date()
    while day <= last_day:
        for period_start, period_end in periods_for_date(day, snapshot):
            interval_start = datetime.combine(day, period_start)
            interval_end = datetime.combine(day, period_end)
            actual_start = max(interval_start, start)
            actual_end = min(interval_end, end)
            if actual_end > actual_start:
                yield actual_start, actual_end
        day += timedelta(days=1)


def working_minutes_between(start: datetime, end: datetime, snapshot: CalendarSnapshot) -> int:
    minutes = 0
    for interval_start, interval_end in _intervals_between(start, end, snapshot):
        minutes += int((interval_end - interval_start).total_seconds() // 60)
    return minutes


def _next_work_interval(start: datetime, snapshot: CalendarSnapshot) -> tuple[datetime, datetime] | None:
    cursor = start
    for _ in range(3660):
        intervals = periods_for_date(cursor.date(), snapshot)
        for period_start, period_end in intervals:
            interval_start = datetime.combine(cursor.date(), period_start)
            interval_end = datetime.combine(cursor.date(), period_end)
            if interval_end > cursor:
                return max(cursor, interval_start), interval_end
        cursor = datetime.combine(cursor.date() + timedelta(days=1), time.min)
    raise ValueError("工作日历在未来十年内没有可用工作时段")


def add_working_minutes(start: datetime, minutes: int, snapshot: CalendarSnapshot) -> datetime:
    if minutes < 0:
        raise ValueError("工作分钟数不能为负数")
    if minutes == 0:
        return start
    remaining = minutes
    cursor = start
    while remaining:
        interval = _next_work_interval(cursor, snapshot)
        if interval is None:
            raise ValueError("工作日历没有可用工作时段")
        interval_start, interval_end = interval
        available = int((interval_end - interval_start).total_seconds() // 60)
        if remaining <= available:
            return interval_start + timedelta(minutes=remaining)
        remaining -= available
        cursor = interval_end + timedelta(minutes=1)
    return cursor


def encode_periods(periods: PeriodsByWeekday) -> str:
    payload = {
        str(weekday): [[start.strftime("%H:%M"), end.strftime("%H:%M")] for start, end in values]
        for weekday, values in periods.items()
    }
    return json.dumps(payload, ensure_ascii=False, sort_keys=True)


def decode_periods(value: str | None) -> PeriodsByWeekday:
    if not value:
        return {}
    payload = json.loads(value)
    return {
        int(weekday): tuple((time.fromisoformat(start), time.fromisoformat(end)) for start, end in values)
        for weekday, values in payload.items()
    }


async def load_calendar_snapshot(db: AsyncSession, calendar_id: int | None = None) -> CalendarSnapshot | None:
    """Load a point-in-time calendar configuration for SLA calculation."""
    from app.workflow.calendar_models import WorkCalendar, WorkCalendarException

    if calendar_id is None:
        calendar = await db.scalar(select(WorkCalendar).where(WorkCalendar.is_default.is_(True), WorkCalendar.is_active.is_(True)).order_by(WorkCalendar.id))
    else:
        calendar = await db.get(WorkCalendar, calendar_id)
    if calendar is None or not calendar.is_active:
        return None
    exceptions = (await db.execute(select(WorkCalendarException).where(WorkCalendarException.calendar_id == calendar.id, WorkCalendarException.is_active.is_(True)))).scalars().all()
    exception_map: dict[date, tuple[Period, ...]] = {}
    for row in exceptions:
        payload = json.loads(row.periods_json or "[]")
        exception_map[row.exception_date] = tuple((time.fromisoformat(item[0]), time.fromisoformat(item[1])) for item in payload)
    return CalendarSnapshot(
        calendar_id=calendar.id, version=calendar.version, timezone=calendar.timezone,
        schedule_type=calendar.schedule_type, weekly_periods=decode_periods(calendar.weekly_periods_json),
        anchor_date=calendar.anchor_date, anchor_is_big_week=calendar.anchor_is_big_week is not False,
        exceptions=exception_map,
    )
