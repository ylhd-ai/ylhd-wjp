"""add optional customer fields to inquiries

Revision ID: 020_add_inquiry_customer_fields
Revises: 019_add_erp_runtime_config
Create Date: 2026-09-21
"""
from alembic import op
import sqlalchemy as sa


revision = "020_add_inquiry_customer_fields"
down_revision = "019_add_erp_runtime_config"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("customer_level", sa.String(length=64), nullable=True))
    op.add_column("orders", sa.Column("quantity", sa.Float(), nullable=True))


def downgrade() -> None:
    op.drop_column("orders", "quantity")
    op.drop_column("orders", "customer_level")
