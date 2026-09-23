import unittest
from datetime import date, datetime, time

from app.workflow.calendar_service import CalendarSnapshot, add_working_minutes, working_minutes_between


def make_calendar(schedule_type="weekly", *, anchor_date=None, anchor_is_big_week=True, exceptions=None):
    weekly_periods = {
        weekday: ((time(8), time(12)), (time(13), time(18)))
        for weekday in range(5)
    }
    if schedule_type in {"single_rest", "big_small_week"}:
        weekly_periods[5] = ((time(8), time(12)), (time(13), time(18)))
    return CalendarSnapshot(
        calendar_id=1,
        version=1,
        timezone="Asia/Shanghai",
        schedule_type=schedule_type,
        weekly_periods=weekly_periods,
        anchor_date=anchor_date,
        anchor_is_big_week=anchor_is_big_week,
        exceptions=exceptions or {},
    )


class WorkingCalendarArithmeticTest(unittest.TestCase):
    def test_add_working_minutes_skips_lunch(self):
        self.assertEqual(
            datetime(2026, 9, 18, 14, 0),
            add_working_minutes(datetime(2026, 9, 18, 11, 30), 90, make_calendar()),
        )

    def test_double_rest_skips_saturday_and_sunday(self):
        self.assertEqual(
            datetime(2026, 9, 21, 9, 30),
            add_working_minutes(datetime(2026, 9, 18, 17, 30), 120, make_calendar()),
        )

    def test_single_rest_counts_saturday(self):
        self.assertEqual(
            datetime(2026, 9, 19, 9, 30),
            add_working_minutes(datetime(2026, 9, 18, 17, 30), 120, make_calendar("single_rest")),
        )

    def test_big_small_week_uses_configured_anchor_week(self):
        snapshot = make_calendar("big_small_week", anchor_date=date(2026, 9, 21), anchor_is_big_week=True)
        self.assertEqual(540, working_minutes_between(datetime(2026, 9, 26, 8), datetime(2026, 9, 26, 18), snapshot))
        self.assertEqual(0, working_minutes_between(datetime(2026, 10, 3, 8), datetime(2026, 10, 3, 18), snapshot))

    def test_holiday_and_makeup_day_override_weekly_schedule(self):
        snapshot = make_calendar(exceptions={
            date(2026, 9, 18): (),
            date(2026, 9, 19): ((time(8), time(12)), (time(13), time(18))),
        })
        self.assertEqual(0, working_minutes_between(datetime(2026, 9, 18, 8), datetime(2026, 9, 18, 18), snapshot))
        self.assertEqual(540, working_minutes_between(datetime(2026, 9, 19, 8), datetime(2026, 9, 19, 18), snapshot))
