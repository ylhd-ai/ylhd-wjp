"""Regression tests for legacy working-calendar values."""

import unittest

from app.admin.calendar_schemas import WorkCalendarUpdate


class WorkCalendarLegacyCompatibilityTest(unittest.TestCase):
    def test_legacy_weekly_value_is_normalized_to_double_rest(self):
        body = WorkCalendarUpdate(
            code="double_rest",
            name="双休工作日历",
            schedule_type="weekly",
        )

        self.assertEqual("double_rest", body.schedule_type)


if __name__ == "__main__":
    unittest.main()
