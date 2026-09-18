"""add ERP order and material synchronization tables

Revision ID: 014
Revises: 013
Create Date: 2026-09-18
"""

from alembic import op
import sqlalchemy as sa


revision = "014"
down_revision = "013"
branch_labels = None
depends_on = None


def _existing_tables() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names())


def _existing_indexes(table: str) -> set[str]:
    return {index["name"] for index in sa.inspect(op.get_bind()).get_indexes(table)}


def _create_table_if_missing(name: str, *columns, constraints: tuple = ()) -> bool:
    if name in _existing_tables():
        return False
    op.create_table(name, *columns, *constraints)
    return True


def _create_index_if_missing(name: str, table: str, columns: list[str]) -> None:
    if name not in _existing_indexes(table):
        op.create_index(name, table, columns)


def _drop_table_if_exists(name: str) -> None:
    # MySQL drops the table together with its indexes; dropping indexes
    # separately would fail when a foreign key still needs them.
    if name in _existing_tables():
        op.drop_table(name)


def upgrade() -> None:
    created = _create_table_if_missing(
        "erp_order_bindings",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sales_order_fid", sa.String(length=64), nullable=False),
        sa.Column("sales_order_entry_id", sa.String(length=64), nullable=False),
        sa.Column("sales_order_no", sa.String(length=64), nullable=True),
        sa.Column("bound_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("bound_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("next_sync_at", sa.DateTime(), nullable=True),
        sa.Column("sync_lock_until", sa.DateTime(), nullable=True),
        sa.Column("last_status_sync_at", sa.DateTime(), nullable=True),
        sa.Column("last_material_sync_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        constraints=(
            sa.UniqueConstraint("order_id", name="uq_erp_order_binding_order"),
            sa.UniqueConstraint("sales_order_fid", "sales_order_entry_id", name="uq_erp_order_binding_sales_entry"),
        ),
    )
    _create_index_if_missing("ix_erp_order_bindings_bound_by", "erp_order_bindings", ["bound_by"])
    _create_index_if_missing("ix_erp_order_bindings_next_sync_at", "erp_order_bindings", ["next_sync_at"])
    _create_index_if_missing("ix_erp_order_bindings_sync_lock_until", "erp_order_bindings", ["sync_lock_until"])

    _create_table_if_missing(
        "erp_order_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("binding_id", sa.Integer(), sa.ForeignKey("erp_order_bindings.id", ondelete="CASCADE"), nullable=False),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("document_status_code", sa.String(length=32), nullable=True),
        sa.Column("mrp_status_code", sa.String(length=32), nullable=True),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("fetched_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    _create_index_if_missing("ix_erp_order_snapshots_binding_id", "erp_order_snapshots", ["binding_id"])
    _create_index_if_missing("ix_erp_order_snapshots_order_id", "erp_order_snapshots", ["order_id"])
    _create_index_if_missing("ix_erp_order_snapshots_fetched_at", "erp_order_snapshots", ["fetched_at"])

    _create_table_if_missing(
        "erp_plan_order_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("binding_id", sa.Integer(), sa.ForeignKey("erp_order_bindings.id", ondelete="CASCADE"), nullable=False),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("external_document_id", sa.String(length=64), nullable=False),
        sa.Column("external_entry_id", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("bill_no", sa.String(length=64), nullable=False),
        sa.Column("sales_order_entry_id", sa.String(length=64), nullable=True),
        sa.Column("sales_order_no", sa.String(length=64), nullable=True),
        sa.Column("project_no", sa.String(length=64), nullable=True),
        sa.Column("material_code", sa.String(length=128), nullable=True),
        sa.Column("quantity", sa.Numeric(18, 4), nullable=True),
        sa.Column("data_source_code", sa.String(length=32), nullable=True),
        sa.Column("document_status_code", sa.String(length=32), nullable=True),
        sa.Column("association_method", sa.String(length=64), nullable=False, server_default="unverified"),
        sa.Column("association_verified", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("fetched_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        constraints=(
            sa.UniqueConstraint("binding_id", "external_document_id", "external_entry_id", name="uq_erp_plan_snapshot_source"),
        ),
    )
    _create_index_if_missing("ix_erp_plan_order_snapshots_binding_id", "erp_plan_order_snapshots", ["binding_id"])
    _create_index_if_missing("ix_erp_plan_order_snapshots_order_id", "erp_plan_order_snapshots", ["order_id"])
    _create_index_if_missing("ix_erp_plan_order_snapshots_fetched_at", "erp_plan_order_snapshots", ["fetched_at"])

    _create_table_if_missing(
        "erp_supply_document_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("binding_id", sa.Integer(), sa.ForeignKey("erp_order_bindings.id", ondelete="CASCADE"), nullable=False),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("parent_id", sa.Integer(), sa.ForeignKey("erp_supply_document_snapshots.id", ondelete="SET NULL"), nullable=True),
        sa.Column("document_kind", sa.String(length=32), nullable=False),
        sa.Column("external_document_id", sa.String(length=64), nullable=False),
        sa.Column("external_entry_id", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("bill_no", sa.String(length=64), nullable=False),
        sa.Column("document_status_code", sa.String(length=32), nullable=True),
        sa.Column("document_status_name", sa.String(length=128), nullable=True),
        sa.Column("creator_name", sa.String(length=128), nullable=True),
        sa.Column("creator_field_verified", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("material_code", sa.String(length=128), nullable=True),
        sa.Column("material_name", sa.String(length=255), nullable=True),
        sa.Column("project_no", sa.String(length=64), nullable=True),
        sa.Column("requested_quantity", sa.Numeric(18, 4), nullable=True),
        sa.Column("quantity", sa.Numeric(18, 4), nullable=True),
        sa.Column("received_quantity", sa.Numeric(18, 4), nullable=True),
        sa.Column("expected_date", sa.DateTime(), nullable=True),
        sa.Column("association_method", sa.String(length=64), nullable=False, server_default="unverified"),
        sa.Column("association_verified", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("eligible_for_auto_transition", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("fetched_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        constraints=(
            sa.UniqueConstraint("binding_id", "external_document_id", "external_entry_id", name="uq_erp_supply_snapshot_source"),
        ),
    )
    _create_index_if_missing("ix_erp_supply_document_snapshots_binding_id", "erp_supply_document_snapshots", ["binding_id"])
    _create_index_if_missing("ix_erp_supply_document_snapshots_order_id", "erp_supply_document_snapshots", ["order_id"])
    _create_index_if_missing("ix_erp_supply_document_snapshots_parent_id", "erp_supply_document_snapshots", ["parent_id"])
    _create_index_if_missing("ix_erp_supply_document_snapshots_document_kind", "erp_supply_document_snapshots", ["document_kind"])
    _create_index_if_missing("ix_erp_supply_document_snapshots_fetched_at", "erp_supply_document_snapshots", ["fetched_at"])

    _create_table_if_missing(
        "erp_sync_runs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("binding_id", sa.Integer(), sa.ForeignKey("erp_order_bindings.id", ondelete="CASCADE"), nullable=False),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("trigger", sa.String(length=32), nullable=False),
        sa.Column("sync_kind", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="running"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
    )
    _create_index_if_missing("ix_erp_sync_runs_binding_id", "erp_sync_runs", ["binding_id"])
    _create_index_if_missing("ix_erp_sync_runs_order_id", "erp_sync_runs", ["order_id"])
    _create_index_if_missing("ix_erp_sync_runs_status", "erp_sync_runs", ["status"])
    _create_index_if_missing("ix_erp_sync_runs_started_at", "erp_sync_runs", ["started_at"])


def downgrade() -> None:
    _drop_table_if_exists("erp_sync_runs")
    _drop_table_if_exists("erp_supply_document_snapshots")
    _drop_table_if_exists("erp_plan_order_snapshots")
    _drop_table_if_exists("erp_order_snapshots")
    _drop_table_if_exists("erp_order_bindings")
