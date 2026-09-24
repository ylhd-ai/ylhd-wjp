"""store the selected start and end dates for calendar exceptions"""

from alembic import op
import sqlalchemy as sa


revision = "029_exception_date_ranges"
down_revision = "028_calendar_hours"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("work_calendar_exceptions", sa.Column("range_start_date", sa.Date(), nullable=True))
    op.add_column("work_calendar_exceptions", sa.Column("range_end_date", sa.Date(), nullable=True))
    op.execute(
        "UPDATE work_calendar_exceptions "
        "SET range_start_date = exception_date, range_end_date = exception_date"
    )


def downgrade() -> None:
    op.drop_column("work_calendar_exceptions", "range_end_date")
    op.drop_column("work_calendar_exceptions", "range_start_date")
