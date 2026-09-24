"""update default working-calendar hours"""

import json

from alembic import op
import sqlalchemy as sa


revision = "028_calendar_hours"
down_revision = "027_norm_calendar_schedule"
branch_labels = None
depends_on = None


def _periods(days: list[int], afternoon_start: str, afternoon_end: str) -> str:
    return json.dumps(
        {str(day): [["08:00", "12:00"], [afternoon_start, afternoon_end]] for day in days},
        ensure_ascii=False,
    )


def _templates(old_start: str, old_end: str, new_start: str, new_end: str) -> list[tuple[str, str, str]]:
    return [
        ("double_rest", _periods([0, 1, 2, 3, 4], old_start, old_end), _periods([0, 1, 2, 3, 4], new_start, new_end)),
        ("single_rest", _periods([0, 1, 2, 3, 4, 5], old_start, old_end), _periods([0, 1, 2, 3, 4, 5], new_start, new_end)),
        ("big_small_week", _periods([0, 1, 2, 3, 4, 5], old_start, old_end), _periods([0, 1, 2, 3, 4, 5], new_start, new_end)),
    ]


def _replace_periods(old_start: str, old_end: str, new_start: str, new_end: str) -> None:
    bind = op.get_bind()
    for code, old_periods, new_periods in _templates(old_start, old_end, new_start, new_end):
        bind.execute(
            sa.text(
                "UPDATE work_calendars SET weekly_periods_json = :new_periods "
                "WHERE code = :code AND weekly_periods_json = :old_periods"
            ),
            {"code": code, "old_periods": old_periods, "new_periods": new_periods},
        )


def upgrade() -> None:
    _replace_periods("13:00", "18:00", "13:30", "17:30")


def downgrade() -> None:
    _replace_periods("13:30", "17:30", "13:00", "18:00")
