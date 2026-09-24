"""add single-account session state to users"""

from alembic import op
import sqlalchemy as sa


revision = "031_single_account_session"
down_revision = "030_bind_sla_default_calendar"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("active_session_id", sa.String(length=64), nullable=True))
    op.add_column("users", sa.Column("active_session_expires_at", sa.DateTime(), nullable=True))
    op.add_column("users", sa.Column("active_session_last_seen_at", sa.DateTime(), nullable=True))
    op.create_index("ix_users_active_session_id", "users", ["active_session_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_users_active_session_id", table_name="users")
    op.drop_column("users", "active_session_last_seen_at")
    op.drop_column("users", "active_session_expires_at")
    op.drop_column("users", "active_session_id")
