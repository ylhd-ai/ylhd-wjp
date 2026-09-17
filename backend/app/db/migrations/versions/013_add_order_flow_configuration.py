"""add continuous order-flow configuration

Revision ID: 013
Revises: 012
Create Date: 2026-09-17
"""
from alembic import op
import sqlalchemy as sa


revision = "013"
down_revision = "012"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "order_stage_configs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("stage_code", sa.String(length=64), nullable=False),
        sa.Column("completion_mode", sa.String(length=16), nullable=False, server_default="any"),
        sa.Column("allowed_return_stage_codes", sa.Text(), nullable=False),
        sa.Column("allowed_skip_stage_codes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.UniqueConstraint("stage_code", name="uq_order_stage_configs_stage_code"),
    )
    op.create_index("ix_order_stage_configs_stage_code", "order_stage_configs", ["stage_code"])


def downgrade():
    op.drop_index("ix_order_stage_configs_stage_code", table_name="order_stage_configs")
    op.drop_table("order_stage_configs")
