"""add user-owned personal tasks"""
from alembic import op
import sqlalchemy as sa


revision = "025_add_personal_tasks"
down_revision = "024_add_reminder_log_context"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if inspector.has_table("personal_tasks"):
        return
    op.create_table(
        "personal_tasks",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("owner_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("due_at", sa.DateTime(), nullable=True),
        sa.Column("priority", sa.String(length=16), nullable=False, server_default="normal"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="pending"),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_personal_tasks_owner_id", "personal_tasks", ["owner_id"])
    op.create_index("ix_personal_tasks_due_at", "personal_tasks", ["due_at"])
    op.create_index("ix_personal_tasks_status", "personal_tasks", ["status"])


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table("personal_tasks"):
        return
    op.drop_index("ix_personal_tasks_status", table_name="personal_tasks")
    op.drop_index("ix_personal_tasks_due_at", table_name="personal_tasks")
    op.drop_index("ix_personal_tasks_owner_id", table_name="personal_tasks")
    op.drop_table("personal_tasks")
