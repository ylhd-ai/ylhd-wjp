"""add direct inquiry file path metadata

Revision ID: 009
Revises: 008
Create Date: 2026-08-12
"""
from alembic import op
import sqlalchemy as sa

revision = "009"
down_revision = "008"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("inquiry_files", sa.Column("current_path", sa.String(length=512), nullable=True))
    op.add_column("inquiry_files", sa.Column("content_type", sa.String(length=128), nullable=True))
    op.add_column("inquiry_files", sa.Column("size_bytes", sa.Integer(), nullable=False, server_default="0"))


def downgrade():
    op.drop_column("inquiry_files", "size_bytes")
    op.drop_column("inquiry_files", "content_type")
    op.drop_column("inquiry_files", "current_path")
