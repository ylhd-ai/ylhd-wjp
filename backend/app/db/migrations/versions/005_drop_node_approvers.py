"""drop legacy node_approvers table

Revision ID: 005
Revises: 004

Phase 7 cleanup: the multi-level approval system (node_approval_levels +
level_approvers) is now the single source of truth for who can approve
what. The legacy `node_approvers` table (per-node approver bindings, edited
through UserManagementPage) is dropped.

Before this migration:
  - All in-flight orders have an order_current_levels row (P0 cleanup)
  - Backend code no longer references NodeApprover
  - The notification sender queries level_approvers instead
  - UserManagementPage no longer edits approver_node_ids

After this migration, the only data controlling approval permission is
the (level_id, version) -> level_approvers bindings, surfaced via the
WorkflowConfigPage node-level edit dialog.
"""
from typing import Sequence, Union
from alembic import op


revision: str = "005"
down_revision: Union[str, None] = "004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_table("node_approvers")


def downgrade() -> None:
    # Reverse-migration: re-create the table as a placeholder so the
    # schema is consistent with the legacy code path. Data is NOT
    # recovered.
    op.create_table(
        "node_approvers",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("node_id", sa.Integer, nullable=False),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("approval_mode", sa.String(20), nullable=True),
    )