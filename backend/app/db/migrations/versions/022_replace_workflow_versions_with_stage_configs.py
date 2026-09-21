"""replace versioned workflow rules with one current rule per stage"""
from __future__ import annotations

import json

from alembic import op
import sqlalchemy as sa


revision = "022"
down_revision = "021_seed_default_admin_password"
branch_labels = None
depends_on = None


STAGE_CODES = (
    "inquiry_start", "bom_supplement", "finance_reference_price", "final_price_confirm",
    "product_drawing", "contract_confirm", "customer_order", "project_form_submit",
    "project_form_supplement", "product_bom_created", "project_materials_complete",
    "erp_order_submitted", "erp_order_reviewed", "pmc_calculation_complete",
    "plan_order_approved", "supply_orders_released", "material_kitting_confirmed",
    "pmc_production_plan_released", "material_picking", "product_manufacturing",
    "wip_inspection", "fqc_sampling", "inner_packaging", "finished_goods_stored",
    "outer_packaging", "shipment_application", "shipment_finance_review", "oqc_sampling",
    "finished_goods_shipped", "case_closed",
)


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _previous(code: str) -> str | None:
    index = STAGE_CODES.index(code)
    return STAGE_CODES[index - 1] if index > 0 else None


def _rule_defaults(code: str) -> dict[str, object]:
    next_code = STAGE_CODES[STAGE_CODES.index(code) + 1] if code != STAGE_CODES[-1] else None
    if code in {"erp_order_reviewed", "pmc_calculation_complete", "supply_orders_released"}:
        mode = ["erp"]
    elif code == "case_closed":
        mode = ["auto"]
    else:
        mode = ["manual"]
    return {
        "enabled": True,
        "completion_modes": _json(mode),
        "file_policy": "edit" if code == "inquiry_start" else ("edit_existing" if STAGE_CODES.index(code) < 11 else "none"),
        "requires_project_no": code == "project_form_supplement",
        "complete_targets_json": _json([next_code] if next_code else []),
        "reject_targets_json": _json([_previous(code)] if _previous(code) else []),
        # This is a generated fallback.  A later node save marks the target
        # as explicitly configured so an intentionally empty target remains empty.
        "reject_targets_configured": False,
        "special_targets_json": _json({"skip": [next_code]} if code == "pmc_calculation_complete" and next_code else {}),
        "reminder_recipients_json": _json([]),
    }


def _table_exists(inspector, name: str) -> bool:
    return name in inspector.get_table_names()


def _drop_fk_if_present(inspector, table: str, constraint: str) -> None:
    for foreign_key in inspector.get_foreign_keys(table):
        if foreign_key.get("name") == constraint:
            op.drop_constraint(constraint, table_name=table, type_="foreignkey")
            return


def _drop_column_if_present(inspector, table: str, column: str) -> None:
    columns = {item["name"] for item in inspector.get_columns(table)}
    if column not in columns:
        return
    indexes = {item["name"] for item in inspector.get_indexes(table)}
    index_name = f"ix_{table}_{column}"
    if index_name in indexes:
        op.drop_index(index_name, table_name=table)
    with op.batch_alter_table(table) as batch:
        batch.drop_column(column)


def _drop_table_if_present(inspector, table: str) -> None:
    if _table_exists(inspector, table):
        op.drop_table(table)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not _table_exists(inspector, "workflow_stage_rules"):
        if _table_exists(inspector, "workflow_stage_rules_node"):
            if _table_exists(inspector, "workflow_stage_rule_assignees_node") and not _table_exists(inspector, "workflow_stage_rule_assignees"):
                op.rename_table("workflow_stage_rule_assignees_node", "workflow_stage_rule_assignees")
            op.rename_table("workflow_stage_rules_node", "workflow_stage_rules")
            inspector = sa.inspect(bind)
        else:
            return
    current_columns = {item["name"] for item in inspector.get_columns("workflow_stage_rules")}
    if "workflow_version_id" not in current_columns:
        # Make a partially completed non-transactional MySQL migration retryable.
        inspector = sa.inspect(bind)
        if _table_exists(inspector, "workflow_stage_rule_assignees_node") and not _table_exists(inspector, "workflow_stage_rule_assignees"):
            op.rename_table("workflow_stage_rule_assignees_node", "workflow_stage_rule_assignees")
        for table, column in (("orders", "workflow_version_id"), ("order_history", "workflow_version_id")):
            inspector = sa.inspect(bind)
            if _table_exists(inspector, table):
                _drop_fk_if_present(inspector, table, f"fk_{table}_workflow_version")
                _drop_column_if_present(inspector, table, column)
        inspector = sa.inspect(bind)
        if _table_exists(inspector, "workflow_config_versions"):
            op.drop_table("workflow_config_versions")
        return

    # MySQL DDL is non-transactional.  Temporary tables from an interrupted
    # copy are safe to discard before restarting the copy from the legacy data.
    inspector = sa.inspect(bind)
    _drop_table_if_present(inspector, "workflow_stage_rule_assignees_node")
    inspector = sa.inspect(bind)
    _drop_table_if_present(inspector, "workflow_stage_rules_node")

    source_id = bind.execute(sa.text(
        "SELECT id FROM workflow_config_versions "
        "WHERE status = 'draft' ORDER BY version_no DESC LIMIT 1"
    )).scalar()
    if source_id is None:
        source_id = bind.execute(sa.text(
            "SELECT id FROM workflow_config_versions "
            "WHERE status = 'published' ORDER BY version_no DESC LIMIT 1"
        )).scalar()
    if source_id is None:
        source_id = bind.execute(sa.text(
            "SELECT id FROM workflow_config_versions ORDER BY version_no DESC LIMIT 1"
        )).scalar()

    op.create_table(
        "workflow_stage_rules_node",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("stage_code", sa.String(length=64), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("completion_modes", sa.String(length=64), nullable=False, server_default="manual"),
        sa.Column("file_policy", sa.String(length=16), nullable=False, server_default="none"),
        sa.Column("requires_project_no", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("complete_targets_json", sa.Text(), nullable=False),
        sa.Column("reject_targets_json", sa.Text(), nullable=False),
        sa.Column("reject_targets_configured", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("special_targets_json", sa.Text(), nullable=False),
        sa.Column("reminder_recipients_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("stage_code", name="uq_workflow_stage_rule_stage_code"),
    )
    op.create_index("ix_workflow_stage_rules_node_stage_code", "workflow_stage_rules_node", ["stage_code"])
    op.create_table(
        "workflow_stage_rule_assignees_node",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("stage_rule_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["stage_rule_id"], ["workflow_stage_rules_node.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("stage_rule_id", "user_id", name="uq_workflow_stage_rule_assignee"),
    )
    op.create_index("ix_workflow_stage_rule_assignees_node_stage_rule_id", "workflow_stage_rule_assignees_node", ["stage_rule_id"])
    op.create_index("ix_workflow_stage_rule_assignees_node_user_id", "workflow_stage_rule_assignees_node", ["user_id"])

    for code in STAGE_CODES:
        defaults = _rule_defaults(code)
        row = None
        if source_id is not None:
            row = bind.execute(sa.text(
                "SELECT id, enabled, completion_modes, file_policy, requires_project_no, "
                "complete_targets_json, reject_targets_json, special_targets_json, reminder_recipients_json "
                "FROM workflow_stage_rules WHERE workflow_version_id = :version_id AND stage_code = :stage_code"
            ), {"version_id": source_id, "stage_code": code}).mappings().first()
        values = dict(defaults)
        if row is not None:
            values.update({key: row[key] for key in defaults if row[key] is not None})
            if not json.loads(values["reject_targets_json"] or "[]"):
                values["reject_targets_json"] = defaults["reject_targets_json"]
                values["reject_targets_configured"] = False
            else:
                values["reject_targets_configured"] = True
        result = bind.execute(sa.text(
            "INSERT INTO workflow_stage_rules_node "
            "(stage_code, enabled, completion_modes, file_policy, requires_project_no, "
                "complete_targets_json, reject_targets_json, reject_targets_configured, special_targets_json, reminder_recipients_json) "
            "VALUES (:stage_code, :enabled, :completion_modes, :file_policy, :requires_project_no, "
            ":complete_targets_json, :reject_targets_json, :reject_targets_configured, :special_targets_json, :reminder_recipients_json)"
        ), {"stage_code": code, **values})
        new_rule_id = result.lastrowid
        if row is not None and _table_exists(inspector, "workflow_stage_rule_assignees"):
            assignees = bind.execute(sa.text(
                "SELECT user_id FROM workflow_stage_rule_assignees WHERE stage_rule_id = :rule_id"
            ), {"rule_id": row["id"]}).scalars().all()
        else:
            assignees = []
        if not assignees and "manual" in json.loads(values["completion_modes"] or "[]"):
            default_admin_id = bind.execute(sa.text(
                "SELECT id FROM users WHERE role = 'admin' AND is_active = 1 ORDER BY id LIMIT 1"
            )).scalar()
            if default_admin_id is not None:
                assignees = [default_admin_id]
        for user_id in assignees:
            bind.execute(sa.text(
                "INSERT INTO workflow_stage_rule_assignees_node (stage_rule_id, user_id) VALUES (:rule_id, :user_id)"
            ), {"rule_id": new_rule_id, "user_id": user_id})

    if _table_exists(inspector, "workflow_stage_rule_assignees"):
        op.drop_table("workflow_stage_rule_assignees")
    op.drop_table("workflow_stage_rules")
    op.rename_table("workflow_stage_rules_node", "workflow_stage_rules")
    op.rename_table("workflow_stage_rule_assignees_node", "workflow_stage_rule_assignees")

    inspector = sa.inspect(bind)
    _drop_fk_if_present(inspector, "orders", "fk_orders_workflow_version")
    _drop_fk_if_present(inspector, "order_history", "fk_order_history_workflow_version")
    _drop_column_if_present(inspector, "orders", "workflow_version_id")
    inspector = sa.inspect(bind)
    _drop_column_if_present(inspector, "order_history", "workflow_version_id")
    inspector = sa.inspect(bind)
    if _table_exists(inspector, "workflow_config_versions"):
        op.drop_table("workflow_config_versions")


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not _table_exists(inspector, "workflow_config_versions"):
        op.create_table(
            "workflow_config_versions",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("version_no", sa.Integer(), nullable=False, unique=True),
            sa.Column("status", sa.String(length=16), nullable=False),
            sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("published_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.Column("published_at", sa.DateTime(), nullable=True),
        )
    version_id = bind.execute(sa.text(
        "INSERT INTO workflow_config_versions (version_no, status, created_by, published_by) "
        "SELECT 1, 'published', MIN(id), MIN(id) FROM users WHERE role = 'admin'"
    )).lastrowid
    if version_id is None:
        version_id = bind.execute(sa.text("SELECT id FROM workflow_config_versions LIMIT 1")).scalar()
    op.add_column("orders", sa.Column("workflow_version_id", sa.Integer(), nullable=True))
    op.add_column("order_history", sa.Column("workflow_version_id", sa.Integer(), nullable=True))
    bind.execute(sa.text("UPDATE orders SET workflow_version_id = :version_id"), {"version_id": version_id})
    bind.execute(sa.text("UPDATE order_history SET workflow_version_id = :version_id"), {"version_id": version_id})
    op.create_table(
        "workflow_stage_rules_legacy",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("workflow_version_id", sa.Integer(), nullable=False),
        sa.Column("stage_code", sa.String(length=64), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("completion_modes", sa.String(length=64), nullable=False),
        sa.Column("file_policy", sa.String(length=16), nullable=False),
        sa.Column("requires_project_no", sa.Boolean(), nullable=False),
        sa.Column("complete_targets_json", sa.Text(), nullable=False),
        sa.Column("reject_targets_json", sa.Text(), nullable=False),
        sa.Column("special_targets_json", sa.Text(), nullable=False),
        sa.Column("reminder_recipients_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    bind.execute(sa.text(
        "INSERT INTO workflow_stage_rules_legacy "
        "(workflow_version_id, stage_code, enabled, completion_modes, file_policy, requires_project_no, "
        "complete_targets_json, reject_targets_json, special_targets_json, reminder_recipients_json) "
        "SELECT :version_id, stage_code, enabled, completion_modes, file_policy, requires_project_no, "
        "complete_targets_json, reject_targets_json, special_targets_json, reminder_recipients_json "
        "FROM workflow_stage_rules"
    ), {"version_id": version_id})
    op.drop_table("workflow_stage_rule_assignees")
    op.drop_table("workflow_stage_rules")
    op.rename_table("workflow_stage_rules_legacy", "workflow_stage_rules")
