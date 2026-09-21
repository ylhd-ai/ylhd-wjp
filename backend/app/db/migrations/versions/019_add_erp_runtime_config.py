"""persist developer-managed ERP runtime configuration

Revision ID: 019_add_erp_runtime_config
Revises: 018_normalize_roles
Create Date: 2026-09-21
"""
from __future__ import annotations

import os

from alembic import op
import sqlalchemy as sa

revision = "019_add_erp_runtime_config"
down_revision = "018_normalize_roles"
branch_labels = None
depends_on = None


def _bool_env(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def upgrade() -> None:
    op.create_table(
        "erp_runtime_config",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("erp_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("status_sync_interval_minutes", sa.Integer(), nullable=False, server_default="2"),
        sa.Column("material_sync_interval_minutes", sa.Integer(), nullable=False, server_default="15"),
        sa.Column("material_sync_scan_seconds", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    table = sa.table(
        "erp_runtime_config",
        sa.column("id", sa.Integer()),
        sa.column("erp_enabled", sa.Boolean()),
        sa.column("status_sync_interval_minutes", sa.Integer()),
        sa.column("material_sync_interval_minutes", sa.Integer()),
        sa.column("material_sync_scan_seconds", sa.Integer()),
    )
    op.bulk_insert(table, [{
        "id": 1,
        "erp_enabled": _bool_env("ERP_ENABLED", False),
        "status_sync_interval_minutes": _int_env("ERP_STATUS_SYNC_INTERVAL_MINUTES", 2),
        "material_sync_interval_minutes": _int_env("ERP_MATERIAL_SYNC_INTERVAL_MINUTES", 15),
        "material_sync_scan_seconds": _int_env("ERP_MATERIAL_SYNC_SCAN_SECONDS", 30),
    }])


def downgrade() -> None:
    op.drop_table("erp_runtime_config")