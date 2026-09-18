"""remove system approval subsystem

Revision ID: 017_remove_system_approval
Revises: 016
Create Date: 2026-09-18
"""
from alembic import op
import sqlalchemy as sa


revision = "017_remove_system_approval"
down_revision = "016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE orders SET status = 'in_progress' WHERE status = 'approved'")
    op.execute("UPDATE order_history SET action = 'stage_complete' WHERE action = 'approve'")
    op.execute("UPDATE order_history SET action = 'stage_reject' WHERE action = 'reject'")
    op.execute("UPDATE users SET role = 'viewer' WHERE role = 'approver'")
    op.drop_table("level_approval_records")
    op.drop_table("order_current_levels")
    op.drop_table("level_approvers")
    op.drop_table("approvals")
    op.drop_table("node_approval_levels")


def downgrade() -> None:
    op.create_table(
        "node_approval_levels",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("node_id", sa.Integer(), nullable=False),
        sa.Column("level_order", sa.Integer(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("name", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("approval_mode", sa.String(length=20), nullable=False, server_default="parallel"),
        sa.Column("required_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("is_active", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
    )
    op.create_table(
        "level_approvers",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("level_id", sa.Integer(), sa.ForeignKey("node_approval_levels.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_table(
        "order_current_levels",
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("node_id", sa.Integer(), nullable=False),
        sa.Column("current_level_id", sa.Integer(), sa.ForeignKey("node_approval_levels.id"), nullable=False),
        sa.Column("level_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("level_status", sa.String(length=20), nullable=False, server_default="in_progress"),
        sa.Column("approved_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_action_at", sa.DateTime(), nullable=True),
        sa.Column("reject_target", sa.String(length=32), nullable=True),
        sa.Column("original_level_id", sa.Integer(), sa.ForeignKey("node_approval_levels.id"), nullable=True),
        sa.Column("original_node_id", sa.Integer(), nullable=True),
    )
    op.create_table(
        "level_approval_records",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("level_id", sa.Integer(), sa.ForeignKey("node_approval_levels.id"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action", sa.String(length=20), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_table(
        "approvals",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id"), nullable=False),
        sa.Column("node_id", sa.Integer(), nullable=False),
        sa.Column("approver_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action", sa.String(length=20), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
