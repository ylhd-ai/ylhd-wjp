"""add workflow modifiers and reminder log business context"""
from alembic import op
import sqlalchemy as sa


revision = "024_add_reminder_log_context"
down_revision = "023_track_manual_reject_targets"
branch_labels = None
depends_on = None


def _columns(table: str) -> set[str]:
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    workflow_columns = _columns("workflow_stage_rules")
    log_columns = _columns("stage_reminder_logs")
    workflow_missing = "updated_by" not in workflow_columns
    log_missing = {"deadline_at", "assignee_user_ids_json"} - log_columns

    if bind.dialect.name == "sqlite":
        if workflow_missing:
            with op.batch_alter_table("workflow_stage_rules", recreate="always") as batch:
                batch.add_column(sa.Column("updated_by", sa.Integer(), nullable=True))
                batch.create_foreign_key("fk_workflow_stage_rules_updated_by", "users", ["updated_by"], ["id"])
        if log_missing:
            with op.batch_alter_table("stage_reminder_logs", recreate="always") as batch:
                if "deadline_at" in log_missing:
                    batch.add_column(sa.Column("deadline_at", sa.DateTime(), nullable=True))
                if "assignee_user_ids_json" in log_missing:
                    batch.add_column(sa.Column("assignee_user_ids_json", sa.Text(), nullable=False, server_default="[]"))
        return

    if workflow_missing:
        op.add_column("workflow_stage_rules", sa.Column("updated_by", sa.Integer(), nullable=True))
        op.create_foreign_key("fk_workflow_stage_rules_updated_by", "workflow_stage_rules", "users", ["updated_by"], ["id"])
    if "deadline_at" in log_missing:
        op.add_column("stage_reminder_logs", sa.Column("deadline_at", sa.DateTime(), nullable=True))
    if "assignee_user_ids_json" in log_missing:
        # MySQL rejects defaults on TEXT columns. Add the column as nullable,
        # backfill existing rows, then enforce the application invariant.
        op.add_column("stage_reminder_logs", sa.Column("assignee_user_ids_json", sa.Text(), nullable=True))
        op.execute(
            sa.text(
                "UPDATE stage_reminder_logs SET assignee_user_ids_json = '[]' "
                "WHERE assignee_user_ids_json IS NULL"
            )
        )
        op.alter_column(
            "stage_reminder_logs",
            "assignee_user_ids_json",
            existing_type=sa.Text(),
            nullable=False,
        )


def downgrade() -> None:
    bind = op.get_bind()
    workflow_columns = _columns("workflow_stage_rules")
    log_columns = _columns("stage_reminder_logs")
    if bind.dialect.name == "sqlite":
        if "updated_by" in workflow_columns:
            with op.batch_alter_table("workflow_stage_rules", recreate="always") as batch:
                batch.drop_constraint("fk_workflow_stage_rules_updated_by", type_="foreignkey")
                batch.drop_column("updated_by")
        if "deadline_at" in log_columns or "assignee_user_ids_json" in log_columns:
            with op.batch_alter_table("stage_reminder_logs", recreate="always") as batch:
                if "assignee_user_ids_json" in log_columns:
                    batch.drop_column("assignee_user_ids_json")
                if "deadline_at" in log_columns:
                    batch.drop_column("deadline_at")
        return

    foreign_keys = {fk.get("name") for fk in sa.inspect(bind).get_foreign_keys("workflow_stage_rules")}
    if "fk_workflow_stage_rules_updated_by" in foreign_keys:
        op.drop_constraint("fk_workflow_stage_rules_updated_by", "workflow_stage_rules", type_="foreignkey")
    if "updated_by" in workflow_columns:
        op.drop_column("workflow_stage_rules", "updated_by")
    if "assignee_user_ids_json" in log_columns:
        op.drop_column("stage_reminder_logs", "assignee_user_ids_json")
    if "deadline_at" in log_columns:
        op.drop_column("stage_reminder_logs", "deadline_at")
