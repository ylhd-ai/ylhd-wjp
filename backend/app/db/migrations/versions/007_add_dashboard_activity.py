"""add short-lived dashboard activity feed

Revision ID: 007
Revises: 006
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "007"
down_revision: Union[str, None] = "006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "dashboard_activity",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column(
            "history_id",
            sa.Integer,
            sa.ForeignKey("order_history.id"),
            nullable=False,
            unique=True,
        ),
        sa.Column("order_id", sa.Integer, sa.ForeignKey("orders.id"), nullable=False),
        sa.Column("from_node", sa.Integer),
        sa.Column("to_node", sa.Integer),
        sa.Column("action", sa.String(20), nullable=False),
        sa.Column("operator_id", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("comment", sa.Text),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_dashboard_activity_history_id", "dashboard_activity", ["history_id"])
    op.create_index("ix_dashboard_activity_order_id", "dashboard_activity", ["order_id"])
    op.create_index("ix_dashboard_activity_created_at", "dashboard_activity", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_dashboard_activity_created_at", table_name="dashboard_activity")
    op.drop_index("ix_dashboard_activity_order_id", table_name="dashboard_activity")
    op.drop_index("ix_dashboard_activity_history_id", table_name="dashboard_activity")
    op.drop_table("dashboard_activity")
