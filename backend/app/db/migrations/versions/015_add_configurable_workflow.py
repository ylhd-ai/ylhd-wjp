"""add versioned workflow rules and stage reminder policies

Revision ID: 015
Revises: 014
Create Date: 2026-09-18
"""
from __future__ import annotations

import json

from alembic import op
import sqlalchemy as sa


revision = "015"
down_revision = "014"
branch_labels = None
depends_on = None


DEFAULT_STAGES = (
    ("inquiry_start", "manual", "edit", False, "bom_supplement", False),
    ("bom_supplement", "manual", "edit", False, "finance_reference_price", False),
    ("finance_reference_price", "manual", "edit", False, "final_price_confirm", False),
    ("final_price_confirm", "manual", "edit", False, "product_drawing", False),
    ("product_drawing", "manual", "edit", False, "contract_confirm", False),
    ("contract_confirm", "manual", "edit", False, "customer_order", False),
    ("customer_order", "manual", "edit", False, "project_form_submit", False),
    ("project_form_submit", "manual", "edit", False, "project_form_supplement", False),
    ("project_form_supplement", "manual", "edit", True, "product_bom_created", False),
    ("product_bom_created", "manual", "edit", False, "project_materials_complete", False),
    ("project_materials_complete", "manual", "edit", False, "erp_order_submitted", False),
    ("erp_order_submitted", "manual", "none", False, "erp_order_reviewed", False),
    ("erp_order_reviewed", "erp", "none", False, "pmc_calculation_complete", False),
    ("pmc_calculation_complete", "erp", "none", False, "plan_order_approved", True),
    ("plan_order_approved", "manual", "none", False, "supply_orders_released", False),
    ("supply_orders_released", "erp", "none", False, "material_kitting_confirmed", False),
    ("material_kitting_confirmed", "manual", "none", False, "pmc_production_plan_released", False),
    ("pmc_production_plan_released", "manual", "none", False, "material_picking", False),
    ("material_picking", "manual", "none", False, "product_manufacturing", False),
    ("product_manufacturing", "manual", "none", False, "wip_inspection", False),
    ("wip_inspection", "manual", "none", False, "fqc_sampling", False),
    ("fqc_sampling", "manual", "none", False, "inner_packaging", False),
    ("inner_packaging", "manual", "none", False, "finished_goods_stored", False),
    ("finished_goods_stored", "manual", "none", False, "outer_packaging", False),
    ("outer_packaging", "manual", "none", False, "shipment_application", False),
    ("shipment_application", "manual", "none", False, "shipment_finance_review", False),
    ("shipment_finance_review", "manual", "none", False, "oqc_sampling", False),
    ("oqc_sampling", "manual", "none", False, "finished_goods_shipped", False),
    ("finished_goods_shipped", "manual", "none", False, "case_closed", False),
    ("case_closed", "auto", "none", False, None, False),
)


def _existing_tables() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names())


def _existing_indexes(table: str) -> set[str]:
    return {index["name"] for index in sa.inspect(op.get_bind()).get_indexes(table)}


def _existing_columns(table: str) -> set[str]:
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table)}


def _existing_foreign_keys(table: str) -> set[str]:
    return {fk["name"] for fk in sa.inspect(op.get_bind()).get_foreign_keys(table) if fk.get("name")}


def _create_table_if_missing(name: str, *columns, constraints: tuple = ()) -> None:
    if name not in _existing_tables():
        op.create_table(name, *columns, *constraints)


def _create_index_if_missing(name: str, table: str, columns: list[str]) -> None:
    if name not in _existing_indexes(table):
        op.create_index(name, table, columns)


def _add_workflow_snapshot_columns() -> None:
    """Use batch rebuilds on SQLite, where ALTER TABLE constraints are unavailable."""
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("orders", recreate="always") as batch:
            batch.add_column(sa.Column("workflow_version_id", sa.Integer(), nullable=True))
            batch.add_column(sa.Column("current_stage_entered_at", sa.DateTime(), nullable=True))
            batch.create_foreign_key(
                "fk_orders_workflow_version",
                "workflow_config_versions",
                ["workflow_version_id"],
                ["id"],
            )
            batch.create_index("ix_orders_workflow_version_id", ["workflow_version_id"])
        with op.batch_alter_table("order_history", recreate="always") as batch:
            batch.add_column(sa.Column("workflow_version_id", sa.Integer(), nullable=True))
            batch.create_foreign_key(
                "fk_order_history_workflow_version",
                "workflow_config_versions",
                ["workflow_version_id"],
                ["id"],
            )
            batch.create_index("ix_order_history_workflow_version_id", ["workflow_version_id"])
        return

    # MySQL: guard every DDL so the migration stays safely re-runnable.
    order_columns = _existing_columns("orders")
    if "workflow_version_id" not in order_columns:
        op.add_column("orders", sa.Column("workflow_version_id", sa.Integer(), nullable=True))
    if "current_stage_entered_at" not in order_columns:
        op.add_column("orders", sa.Column("current_stage_entered_at", sa.DateTime(), nullable=True))
    if "fk_orders_workflow_version" not in _existing_foreign_keys("orders"):
        op.create_foreign_key("fk_orders_workflow_version", "orders", "workflow_config_versions", ["workflow_version_id"], ["id"])
    _create_index_if_missing("ix_orders_workflow_version_id", "orders", ["workflow_version_id"])
    if "workflow_version_id" not in _existing_columns("order_history"):
        op.add_column("order_history", sa.Column("workflow_version_id", sa.Integer(), nullable=True))
    if "fk_order_history_workflow_version" not in _existing_foreign_keys("order_history"):
        op.create_foreign_key("fk_order_history_workflow_version", "order_history", "workflow_config_versions", ["workflow_version_id"], ["id"])
    _create_index_if_missing("ix_order_history_workflow_version_id", "order_history", ["workflow_version_id"])


def _require_order_snapshot_columns() -> None:
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("orders", recreate="always") as batch:
            batch.alter_column("workflow_version_id", existing_type=sa.Integer(), nullable=False)
            batch.alter_column("current_stage_entered_at", existing_type=sa.DateTime(), nullable=False)
        return

    op.alter_column("orders", "workflow_version_id", existing_type=sa.Integer(), nullable=False)
    op.alter_column("orders", "current_stage_entered_at", existing_type=sa.DateTime(), nullable=False)


def _drop_workflow_snapshot_columns() -> None:
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("order_history", recreate="always") as batch:
            batch.drop_index("ix_order_history_workflow_version_id")
            batch.drop_constraint("fk_order_history_workflow_version", type_="foreignkey")
            batch.drop_column("workflow_version_id")
        with op.batch_alter_table("orders", recreate="always") as batch:
            batch.drop_index("ix_orders_workflow_version_id")
            batch.drop_constraint("fk_orders_workflow_version", type_="foreignkey")
            batch.drop_column("current_stage_entered_at")
            batch.drop_column("workflow_version_id")
        return

    # MySQL: drop the FK first (it needs the index), then the index, then the column.
    if "fk_order_history_workflow_version" in _existing_foreign_keys("order_history"):
        op.drop_constraint("fk_order_history_workflow_version", "order_history", type_="foreignkey")
    if "ix_order_history_workflow_version_id" in _existing_indexes("order_history"):
        op.drop_index("ix_order_history_workflow_version_id", table_name="order_history")
    if "workflow_version_id" in _existing_columns("order_history"):
        op.drop_column("order_history", "workflow_version_id")
    if "fk_orders_workflow_version" in _existing_foreign_keys("orders"):
        op.drop_constraint("fk_orders_workflow_version", "orders", type_="foreignkey")
    if "ix_orders_workflow_version_id" in _existing_indexes("orders"):
        op.drop_index("ix_orders_workflow_version_id", table_name="orders")
    order_columns = _existing_columns("orders")
    if "workflow_version_id" in order_columns:
        op.drop_column("orders", "workflow_version_id")
    if "current_stage_entered_at" in order_columns:
        op.drop_column("orders", "current_stage_entered_at")


def upgrade() -> None:
    _create_table_if_missing(
        "workflow_config_versions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("published_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("published_at", sa.DateTime(), nullable=True),
        constraints=(
            sa.UniqueConstraint("version_no", name="uq_workflow_config_version_no"),
        ),
    )
    _create_index_if_missing("ix_workflow_config_versions_status", "workflow_config_versions", ["status"])
    _create_table_if_missing(
        "workflow_stage_rules",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("workflow_version_id", sa.Integer(), sa.ForeignKey("workflow_config_versions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("stage_code", sa.String(length=64), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("completion_modes", sa.String(length=64), nullable=False, server_default="manual"),
        sa.Column("file_policy", sa.String(length=16), nullable=False, server_default="none"),
        sa.Column("requires_project_no", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("complete_targets_json", sa.Text(), nullable=False),
        sa.Column("reject_targets_json", sa.Text(), nullable=False),
        sa.Column("special_targets_json", sa.Text(), nullable=False),
        sa.Column("reminder_recipients_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        constraints=(
            sa.UniqueConstraint("workflow_version_id", "stage_code", name="uq_workflow_version_stage_rule"),
        ),
    )
    _create_index_if_missing("ix_workflow_stage_rules_workflow_version_id", "workflow_stage_rules", ["workflow_version_id"])
    _create_table_if_missing(
        "workflow_stage_rule_assignees",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("stage_rule_id", sa.Integer(), sa.ForeignKey("workflow_stage_rules.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        constraints=(
            sa.UniqueConstraint("stage_rule_id", "user_id", name="uq_workflow_stage_rule_assignee"),
        ),
    )
    _create_index_if_missing("ix_workflow_stage_rule_assignees_stage_rule_id", "workflow_stage_rule_assignees", ["stage_rule_id"])
    _create_index_if_missing("ix_workflow_stage_rule_assignees_user_id", "workflow_stage_rule_assignees", ["user_id"])
    _create_table_if_missing(
        "stage_sla_rules",
        sa.Column("stage_code", sa.String(length=64), primary_key=True),
        sa.Column("limit_minutes", sa.Integer(), nullable=False),
        sa.Column("calendar_mode", sa.String(length=16), nullable=False, server_default="natural"),
        sa.Column("first_remind_minutes", sa.Integer(), nullable=True),
        sa.Column("overdue_repeat_minutes", sa.Integer(), nullable=True),
        sa.Column("recipient_types_json", sa.Text(), nullable=False),
        sa.Column("updated_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    _create_table_if_missing(
        "stage_reminder_logs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("stage_code", sa.String(length=64), nullable=False),
        sa.Column("reminder_type", sa.String(length=32), nullable=False),
        sa.Column("trigger_at", sa.DateTime(), nullable=False),
        sa.Column("recipients_json", sa.Text(), nullable=False),
        sa.Column("outbox_id", sa.Integer(), sa.ForeignKey("notification_outbox.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        constraints=(
            sa.UniqueConstraint("order_id", "stage_code", "reminder_type", "trigger_at", name="uq_stage_reminder_delivery"),
        ),
    )
    _create_index_if_missing("ix_stage_reminder_logs_order_id", "stage_reminder_logs", ["order_id"])

    _add_workflow_snapshot_columns()

    connection = op.get_bind()
    seed_user_id = connection.execute(sa.text("SELECT id FROM users ORDER BY CASE WHEN role = 'admin' THEN 0 ELSE 1 END, id LIMIT 1")).scalar()
    if seed_user_id is None:
        raise RuntimeError("workflow migration requires the default administrator user")

    existing_version_id = connection.execute(sa.text("SELECT id FROM workflow_config_versions WHERE version_no = 1")).scalar()
    if existing_version_id is None:
        result = connection.execute(
            sa.text(
                "INSERT INTO workflow_config_versions (version_no, status, created_by, published_by, published_at) "
                "VALUES (1, 'published', :user_id, :user_id, CURRENT_TIMESTAMP)"
            ),
            {"user_id": seed_user_id},
        )
        version_id = result.lastrowid or connection.execute(sa.text("SELECT id FROM workflow_config_versions WHERE version_no = 1")).scalar()
    else:
        version_id = existing_version_id

    stage_rule_table = sa.table(
        "workflow_stage_rules",
        sa.column("workflow_version_id", sa.Integer()),
        sa.column("stage_code", sa.String()),
        sa.column("enabled", sa.Boolean()),
        sa.column("completion_modes", sa.String()),
        sa.column("file_policy", sa.String()),
        sa.column("requires_project_no", sa.Boolean()),
        sa.column("complete_targets_json", sa.Text()),
        sa.column("reject_targets_json", sa.Text()),
        sa.column("special_targets_json", sa.Text()),
        sa.column("reminder_recipients_json", sa.Text()),
    )
    existing_codes = set(connection.execute(sa.text("SELECT stage_code FROM workflow_stage_rules WHERE workflow_version_id = :version_id"), {"version_id": version_id}).scalars())
    for stage_code, completion_mode, file_policy, requires_project_no, target, allow_skip in DEFAULT_STAGES:
        if stage_code in existing_codes:
            continue
        op.bulk_insert(
            stage_rule_table,
            [{
                "workflow_version_id": version_id,
                "stage_code": stage_code,
                "enabled": True,
                "completion_modes": completion_mode,
                "file_policy": file_policy,
                "requires_project_no": requires_project_no,
                "complete_targets_json": json.dumps([target] if target else []),
                "reject_targets_json": json.dumps([]),
                "special_targets_json": json.dumps({"skip": [target]} if allow_skip and target else {}),
                "reminder_recipients_json": json.dumps([]),
            }],
        )

    rule_ids = dict(connection.execute(sa.text("SELECT id, stage_code FROM workflow_stage_rules WHERE workflow_version_id = :version_id"), {"version_id": version_id}).all())
    legacy_assignees = connection.execute(sa.text("SELECT stage_code, user_id FROM order_stage_assignees")).all()
    for stage_code, user_id in legacy_assignees:
        rule_id = rule_ids.get(stage_code)
        if rule_id is None:
            continue
        exists = connection.execute(
            sa.text("SELECT 1 FROM workflow_stage_rule_assignees WHERE stage_rule_id = :rule_id AND user_id = :user_id"),
            {"rule_id": rule_id, "user_id": user_id},
        ).scalar()
        if not exists:
            connection.execute(
                sa.text("INSERT INTO workflow_stage_rule_assignees (stage_rule_id, user_id) VALUES (:rule_id, :user_id)"),
                {"rule_id": rule_id, "user_id": user_id},
            )

    connection.execute(sa.text("UPDATE orders SET workflow_version_id = :version_id WHERE workflow_version_id IS NULL"), {"version_id": version_id})
    connection.execute(sa.text("UPDATE orders SET current_stage_entered_at = COALESCE(updated_at, created_at, CURRENT_TIMESTAMP) WHERE current_stage_entered_at IS NULL"))
    connection.execute(sa.text("UPDATE order_history SET workflow_version_id = :version_id WHERE workflow_version_id IS NULL"), {"version_id": version_id})
    _require_order_snapshot_columns()


def _drop_table_if_exists(name: str) -> None:
    # MySQL drops the table together with its indexes; dropping indexes
    # separately would fail when a foreign key still needs them.
    if name in _existing_tables():
        op.drop_table(name)


def downgrade() -> None:
    _drop_workflow_snapshot_columns()
    _drop_table_if_exists("stage_reminder_logs")
    _drop_table_if_exists("stage_sla_rules")
    _drop_table_if_exists("workflow_stage_rule_assignees")
    _drop_table_if_exists("workflow_stage_rules")
    _drop_table_if_exists("workflow_config_versions")
