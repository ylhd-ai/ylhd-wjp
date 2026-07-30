"""add version columns for level versioning

Revision ID: 003
Revises: 002

Phase 4.2 of the multi-level approval feature. Adds version-based
configuration management so that admin edits to a level do not
affect orders that have already entered it.

  - node_approval_levels.version: monotonically increasing per
    (node_id, level_order). The row with the max(version) is the
    "active" version that new orders use. Old rows remain for audit.
  - level_approvers.version: matches NodeApprovalLevel.version at the
    time the binding was created. Approval matching uses
    (level_id, user_id, version) to honor the snapshot.
  - order_current_levels.level_version: snapshot of the level's
    version when the order entered. Used for approval matching.

Unique constraints are widened from (node_id, level_order) and
(level_id, user_id) to also include version, allowing multiple
historical rows for the same logical level.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- node_approval_levels: add version, drop old unique, add new ---
    op.add_column(
        "node_approval_levels",
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
    )
    op.drop_constraint("uq_node_level_order", "node_approval_levels", type_="unique")
    op.create_unique_constraint(
        "uq_node_level_order_version",
        "node_approval_levels",
        ["node_id", "level_order", "version"],
    )
    op.create_index(
        "ix_node_level_order_version",
        "node_approval_levels",
        ["node_id", "level_order", "version"],
    )

    # --- level_approvers: add version, drop old unique, add new ---
    op.add_column(
        "level_approvers",
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
    )
    op.drop_constraint("uq_level_user", "level_approvers", type_="unique")
    op.create_unique_constraint(
        "uq_level_user_version",
        "level_approvers",
        ["level_id", "user_id", "version"],
    )

    # --- order_current_levels: add level_version snapshot ---
    op.add_column(
        "order_current_levels",
        sa.Column("level_version", sa.Integer, nullable=False, server_default="1"),
    )


def downgrade() -> None:
    # --- order_current_levels ---
    op.drop_column("order_current_levels", "level_version")

    # --- level_approvers ---
    op.drop_constraint("uq_level_user_version", "level_approvers", type_="unique")
    op.create_unique_constraint(
        "uq_level_user", "level_approvers", ["level_id", "user_id"]
    )
    op.drop_column("level_approvers", "version")

    # --- node_approval_levels ---
    op.drop_index("ix_node_level_order_version", "node_approval_levels")
    op.drop_constraint("uq_node_level_order_version", "node_approval_levels", type_="unique")
    op.create_unique_constraint(
        "uq_node_level_order", "node_approval_levels", ["node_id", "level_order"]
    )
    op.drop_column("node_approval_levels", "version")
