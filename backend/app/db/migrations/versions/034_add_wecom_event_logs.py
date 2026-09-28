"""add idempotent Enterprise WeChat event log"""

from alembic import op
import sqlalchemy as sa


revision = "034_add_wecom_event_logs"
down_revision = "033_rebuild_admin_accounts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "wecom_event_logs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("event_id", sa.String(128), nullable=False),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("userid", sa.String(64), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="received"),
        # MySQL rejects DEFAULT expressions on TEXT columns. The ORM model and
        # event service provide the JSON value on insert, so no DB default is
        # needed here.
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("received_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("processed_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("event_id", name="uq_wecom_event_log_event_id"),
    )
    op.create_index("ix_wecom_event_logs_userid", "wecom_event_logs", ["userid"])


def downgrade() -> None:
    op.drop_index("ix_wecom_event_logs_userid", table_name="wecom_event_logs")
    op.drop_table("wecom_event_logs")
