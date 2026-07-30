"""add is_active flag for soft-delete of node approval levels

Revision ID: 004
Revises: 003

Phase 5: when an admin removes a level from a node via the
node-level edit dialog, we want to keep the historical row for audit but
exclude it from the "active" set of levels. The is_active flag (=1 for
active, =0 for soft-deleted) makes that possible without renumbering
existing level_orders.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "004"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "node_approval_levels",
        sa.Column("is_active", sa.Integer, nullable=False, server_default="1"),
    )
    op.create_index(
        "ix_node_active",
        "node_approval_levels",
        ["node_id", "level_order", "is_active"],
    )


def downgrade() -> None:
    op.drop_index("ix_node_active", "node_approval_levels")
    op.drop_column("node_approval_levels", "is_active")
