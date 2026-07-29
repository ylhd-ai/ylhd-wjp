"""create level approval tables and migrate data from node_approvers

Revision ID: 002
Revises: 001
Create Date: 2026-07-28

Phase 1 of the multi-level approval feature. Creates 4 new tables and
migrates existing node_approvers data into the new structure:
  - Each node with node_approvers gets 1 level (level_order=1, mode=parallel, required_count=1)
  - Original (node_id, user_id) pairs become level_approvers
  - Nodes 1-6 with no node_approvers get 1 empty level (admin can fill later)

Note: node_approvers table is preserved (not dropped) per project decision.
It will be removed in a later cleanup migration after Phase 3 is verified.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- node_approval_levels ---
    op.create_table(
        "node_approval_levels",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("node_id", sa.Integer, nullable=False, index=True),
        sa.Column("level_order", sa.Integer, nullable=False),
        sa.Column("name", sa.String(64), nullable=False, server_default=""),
        sa.Column("approval_mode", sa.String(20), nullable=False, server_default="parallel"),
        sa.Column("required_count", sa.Integer, nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now()),
        sa.UniqueConstraint("node_id", "level_order", name="uq_node_level_order"),
    )

    # --- level_approvers ---
    op.create_table(
        "level_approvers",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("level_id", sa.Integer, sa.ForeignKey("node_approval_levels.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False, index=True),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.UniqueConstraint("level_id", "user_id", name="uq_level_user"),
    )

    # --- order_current_levels ---
    op.create_table(
        "order_current_levels",
        sa.Column("order_id", sa.Integer, sa.ForeignKey("orders.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("node_id", sa.Integer, nullable=False),
        sa.Column("current_level_id", sa.Integer, sa.ForeignKey("node_approval_levels.id"), nullable=False),
        sa.Column("level_status", sa.String(20), nullable=False, server_default="in_progress"),
        sa.Column("approved_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("last_action_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("reject_target", sa.String(32), nullable=True),
        sa.Column("original_level_id", sa.Integer, sa.ForeignKey("node_approval_levels.id"), nullable=True),
        sa.Column("original_node_id", sa.Integer, nullable=True),
    )

    # --- level_approval_records ---
    op.create_table(
        "level_approval_records",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("order_id", sa.Integer, sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("level_id", sa.Integer, sa.ForeignKey("node_approval_levels.id"), nullable=False, index=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action", sa.String(20), nullable=False),
        sa.Column("comment", sa.Text),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now(), index=True),
    )

    # ============================================================
    # Data migration: node_approvers -> node_approval_levels + level_approvers
    # ============================================================

    # Step 1: For each distinct node_id in node_approvers, create 1 level
    op.execute(sa.text("""
        INSERT INTO node_approval_levels (node_id, level_order, name, approval_mode, required_count)
        SELECT DISTINCT node_id, 1, '', 'parallel', 1
        FROM node_approvers
    """))

    # Step 2: For each (node_id, user_id) in node_approvers, create level_approver
    op.execute(sa.text("""
        INSERT INTO level_approvers (level_id, user_id)
        SELECT l.id, na.user_id
        FROM node_approvers na
        JOIN node_approval_levels l
          ON l.node_id = na.node_id AND l.level_order = 1
    """))

    # Step 3: For nodes 1-6 that have no level, create 1 empty level
    op.execute(sa.text("""
        INSERT INTO node_approval_levels (node_id, level_order, name, approval_mode, required_count)
        SELECT n.node_id, 1, '', 'parallel', 1
        FROM (
            SELECT 1 AS node_id UNION ALL SELECT 2 UNION ALL SELECT 3
            UNION ALL SELECT 4 UNION ALL SELECT 5 UNION ALL SELECT 6
        ) n
        WHERE NOT EXISTS (
            SELECT 1 FROM node_approval_levels l WHERE l.node_id = n.node_id
        )
    """))


def downgrade() -> None:
    op.drop_table("level_approval_records")
    op.drop_table("order_current_levels")
    op.drop_table("level_approvers")
    op.drop_table("node_approval_levels")
