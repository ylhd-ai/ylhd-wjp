"""track whether a reject target was explicitly configured"""
from alembic import op
import sqlalchemy as sa


revision = "023_track_manual_reject_targets"
down_revision = "022"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"]: column for column in inspector.get_columns("workflow_stage_rules")}
    existing = columns.get("reject_targets_configured")
    if existing is None:
        op.add_column(
            "workflow_stage_rules",
            sa.Column("reject_targets_configured", sa.Boolean(), nullable=True),
        )
    elif not existing.get("nullable", False):
        # Revision 022 already populated this flag while rebuilding the table.
        return
    op.execute(
        sa.text(
            "UPDATE workflow_stage_rules SET reject_targets_configured = "
            "CASE WHEN reject_targets_json IS NULL OR reject_targets_json IN ('', '[]') "
            "THEN 0 ELSE 1 END WHERE reject_targets_configured IS NULL"
        )
    )
    op.alter_column(
        "workflow_stage_rules",
        "reject_targets_configured",
        existing_type=sa.Boolean(),
        nullable=False,
        server_default=sa.true(),
    )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("workflow_stage_rules")}
    if "reject_targets_configured" in columns:
        op.drop_column("workflow_stage_rules", "reject_targets_configured")
