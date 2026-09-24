"""bind existing SLA rules to the default working calendar"""

from alembic import op


revision = "030_bind_sla_default_calendar"
down_revision = "029_exception_date_ranges"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "UPDATE stage_sla_rules AS rules "
        "JOIN work_calendars AS calendars "
        "ON calendars.is_default = 1 AND calendars.is_active = 1 "
        "SET rules.calendar_mode = 'working_day', rules.calendar_id = calendars.id "
        "WHERE rules.calendar_mode = 'natural' AND rules.calendar_id IS NULL"
    )


def downgrade() -> None:
    op.execute(
        "UPDATE stage_sla_rules AS rules "
        "JOIN work_calendars AS calendars ON calendars.id = rules.calendar_id "
        "SET rules.calendar_mode = 'natural', rules.calendar_id = NULL "
        "WHERE rules.calendar_mode = 'working_day' AND calendars.is_default = 1"
    )
