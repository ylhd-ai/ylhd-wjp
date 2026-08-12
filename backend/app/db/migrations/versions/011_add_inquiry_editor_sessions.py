"""add inquiry editor sessions

Revision ID: 011
Revises: 010
Create Date: 2026-08-12
"""
from alembic import op
import sqlalchemy as sa


revision = "011"
down_revision = "010"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "inquiry_editor_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("file_id", sa.Integer(), sa.ForeignKey("inquiry_files.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("document_key", sa.String(length=128), nullable=False),
        sa.Column("is_open", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("has_unsaved_changes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.String(length=255), nullable=True),
        sa.Column("saved_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
    )
    op.create_index("ix_inquiry_editor_sessions_order_id", "inquiry_editor_sessions", ["order_id"])
    op.create_index("ix_inquiry_editor_sessions_file_id", "inquiry_editor_sessions", ["file_id"])


def downgrade():
    op.drop_index("ix_inquiry_editor_sessions_file_id", table_name="inquiry_editor_sessions")
    op.drop_index("ix_inquiry_editor_sessions_order_id", table_name="inquiry_editor_sessions")
    op.drop_table("inquiry_editor_sessions")
