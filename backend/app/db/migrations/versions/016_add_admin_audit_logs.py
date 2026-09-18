"""add admin audit log table

Revision ID: 016
Revises: 015
Create Date: 2026-09-18
"""

from alembic import op
import sqlalchemy as sa


revision = "016"
down_revision = "015"
branch_labels = None
depends_on = None


def _existing_tables() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names())


def _existing_indexes(table: str) -> set[str]:
    return {index["name"] for index in sa.inspect(op.get_bind()).get_indexes(table)}


def upgrade() -> None:
    if "admin_audit_logs" not in _existing_tables():
        op.create_table(
            "admin_audit_logs",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("admin_id", sa.Integer(), nullable=False),
            sa.Column("admin_name", sa.String(length=128), nullable=False, server_default=""),
            sa.Column("action", sa.String(length=64), nullable=False),
            sa.Column("target", sa.String(length=128), nullable=False),
            sa.Column("detail_json", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        )
        if "ix_admin_audit_logs_admin_id" not in _existing_indexes("admin_audit_logs"):
            op.create_index("ix_admin_audit_logs_admin_id", "admin_audit_logs", ["admin_id"])
        if "ix_admin_audit_logs_action" not in _existing_indexes("admin_audit_logs"):
            op.create_index("ix_admin_audit_logs_action", "admin_audit_logs", ["action"])


def downgrade() -> None:
    if "admin_audit_logs" in _existing_tables():
        op.drop_table("admin_audit_logs")
