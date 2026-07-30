"""initial: create core tables

Revision ID: 001
Revises:
Create Date: 2026-07-20
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- users ---
    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("wecom_userid", sa.String(64), unique=True, nullable=False, index=True),
        sa.Column("display_name", sa.String(64), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(20), server_default="viewer"),
        sa.Column("is_active", sa.Boolean, server_default="1"),
        sa.Column("wecom_status", sa.Integer, server_default="1"),
        sa.Column("wecom_synced_at", sa.DateTime),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    )

    # --- node_approvers ---
    op.create_table(
        "node_approvers",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("node_id", sa.Integer, nullable=False),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("approval_mode", sa.String(20), server_default="any"),
        sa.UniqueConstraint("node_id", "user_id"),
    )

    # --- node_transitions ---
    op.create_table(
        "node_transitions",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("from_node", sa.Integer, nullable=False),
        sa.Column("to_node", sa.Integer, nullable=False),
        sa.UniqueConstraint("from_node", "to_node"),
    )

    # --- orders ---
    op.create_table(
        "orders",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("order_no", sa.String(32), unique=True, nullable=False, index=True),
        sa.Column("customer_name", sa.String(128), nullable=False),
        sa.Column("product_desc", sa.Text),
        sa.Column("amount", sa.Float, server_default="0"),
        sa.Column("delivery_date", sa.DateTime),
        sa.Column("current_node_id", sa.Integer, nullable=False, server_default="1"),
        sa.Column("status", sa.String(20), server_default="pending"),
        sa.Column("version", sa.Integer, server_default="1"),
        sa.Column("created_by", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now()),
    )

    # --- order_history ---
    op.create_table(
        "order_history",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("order_id", sa.Integer, sa.ForeignKey("orders.id"), nullable=False, index=True),
        sa.Column("from_node", sa.Integer),
        sa.Column("to_node", sa.Integer),
        sa.Column("action", sa.String(20), nullable=False),
        sa.Column("operator_id", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("comment", sa.Text),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    )

    # --- approvals ---
    op.create_table(
        "approvals",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("order_id", sa.Integer, sa.ForeignKey("orders.id"), nullable=False, index=True),
        sa.Column("node_id", sa.Integer, nullable=False),
        sa.Column("approver_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action", sa.String(20), nullable=False),
        sa.Column("comment", sa.Text),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    )

    # --- notification_outbox ---
    op.create_table(
        "notification_outbox",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("order_id", sa.Integer, sa.ForeignKey("orders.id"), nullable=False, index=True),
        sa.Column("touser", sa.String(256), nullable=False),
        sa.Column("msg_type", sa.String(32), server_default="textcard"),
        sa.Column("content", sa.Text),
        sa.Column("status", sa.String(16), server_default="pending"),
        sa.Column("retry_count", sa.Integer, server_default="0"),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    )

    # --- seed default admin user ---
    op.execute(sa.text("""
        INSERT INTO users (wecom_userid, display_name, password_hash, role, is_active, wecom_status)
        VALUES ("admin", "管理员", "", "admin", 1, 1)
    """))

    # --- seed default node transitions ---
    transitions = [
        (1, 2), (2, 1), (2, 3), (3, 4),
        (4, 5), (5, 4), (5, 6),
    ]
    for f, t in transitions:
        op.execute(sa.text(
            f"INSERT INTO node_transitions (from_node, to_node) VALUES ({f}, {t})"
        ))


def downgrade() -> None:
    op.drop_table("notification_outbox")
    op.drop_table("approvals")
    op.drop_table("order_history")
    op.drop_table("orders")
    op.drop_table("node_transitions")
    op.drop_table("node_approvers")
    op.drop_table("users")
