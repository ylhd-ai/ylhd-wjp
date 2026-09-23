"""normalize the legacy weekly working-calendar value"""

from alembic import op
import sqlalchemy as sa


revision = "027_norm_calendar_schedule"
down_revision = "026_add_work_calendars"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "work_calendars" in inspector.get_table_names():
        op.execute(
            sa.text(
                "UPDATE work_calendars "
                "SET schedule_type = 'double_rest' "
                "WHERE schedule_type = 'weekly'"
            )
        )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "work_calendars" in inspector.get_table_names():
        op.execute(
            sa.text(
                "UPDATE work_calendars "
                "SET schedule_type = 'weekly' "
                "WHERE code = 'double_rest' AND schedule_type = 'double_rest'"
            )
        )
