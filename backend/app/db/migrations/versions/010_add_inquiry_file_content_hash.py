"""add inquiry file content hash

Revision ID: 010
Revises: 009
Create Date: 2026-08-12
"""
from alembic import op
import sqlalchemy as sa

revision = "010"
down_revision = "009"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("inquiry_files", sa.Column("content_hash", sa.String(length=64), nullable=True))


def downgrade():
    op.drop_column("inquiry_files", "content_hash")
