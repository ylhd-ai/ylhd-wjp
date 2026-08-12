"""add inquiry workflow files

Revision ID: 008
Revises: 007
Create Date: 2026-08-12
"""
from alembic import op
import sqlalchemy as sa

revision = "008"
down_revision = "007"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("orders", sa.Column("inquiry_no", sa.String(length=64), nullable=True))
    op.add_column("orders", sa.Column("project_no", sa.String(length=64), nullable=True))
    op.add_column("orders", sa.Column("current_stage_code", sa.String(length=64), nullable=True))
    op.create_index("ix_orders_inquiry_no", "orders", ["inquiry_no"], unique=True)
    op.create_index("ix_orders_current_stage_code", "orders", ["current_stage_code"])
    op.add_column("order_history", sa.Column("from_stage_code", sa.String(length=64), nullable=True))
    op.add_column("order_history", sa.Column("to_stage_code", sa.String(length=64), nullable=True))
    op.create_table("order_stage_assignees",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("stage_code", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.UniqueConstraint("stage_code", "user_id", name="uq_stage_assignee"),
    )
    op.create_index("ix_order_stage_assignees_stage_code", "order_stage_assignees", ["stage_code"])
    op.create_index("ix_order_stage_assignees_user_id", "order_stage_assignees", ["user_id"])
    op.create_table("inquiry_files",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("original_name", sa.String(length=255), nullable=False),
        sa.Column("uploaded_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("current_version_id", sa.Integer(), nullable=True),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table("inquiry_file_versions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("file_id", sa.Integer(), sa.ForeignKey("inquiry_files.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("relative_path", sa.String(length=512), nullable=False),
        sa.Column("content_type", sa.String(length=128), nullable=True),
        sa.Column("size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("stage_code", sa.String(length=64), nullable=False),
        sa.Column("saved_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("save_source", sa.String(length=32), nullable=False, server_default="upload"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table("inquiry_file_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("file_id", sa.Integer(), sa.ForeignKey("inquiry_files.id", ondelete="SET NULL"), nullable=True),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("operator_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("stage_code", sa.String(length=64), nullable=True),
        sa.Column("detail", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table("order_archives",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("archive_version", sa.Integer(), nullable=False),
        sa.Column("relative_path", sa.String(length=512), nullable=False),
        sa.Column("archived_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP")),
    )


def downgrade():
    op.drop_table("order_archives")
    op.drop_table("inquiry_file_events")
    op.drop_table("inquiry_file_versions")
    op.drop_table("inquiry_files")
    op.drop_index("ix_order_stage_assignees_user_id", table_name="order_stage_assignees")
    op.drop_index("ix_order_stage_assignees_stage_code", table_name="order_stage_assignees")
    op.drop_table("order_stage_assignees")
    op.drop_column("order_history", "to_stage_code")
    op.drop_column("order_history", "from_stage_code")
    op.drop_index("ix_orders_current_stage_code", table_name="orders")
    op.drop_index("ix_orders_inquiry_no", table_name="orders")
    op.drop_column("orders", "current_stage_code")
    op.drop_column("orders", "project_no")
    op.drop_column("orders", "inquiry_no")
