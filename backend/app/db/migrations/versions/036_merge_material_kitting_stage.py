"""merge supply-order release into manual material-kitting confirmation"""

from __future__ import annotations

import json

from alembic import op
import sqlalchemy as sa


revision = "036_merge_material_kitting_stage"
down_revision = "035_remove_process_inspection"
branch_labels = None
depends_on = None

OLD_STAGE_CODE = "supply_orders_released"
NEW_STAGE_CODE = "material_kitting_confirmed"
OUTER_PACKAGING = "outer_packaging"


def _tables(bind) -> set[str]:
    return set(sa.inspect(bind).get_table_names())


def _replace_code(value: object, source: str, target: str) -> object:
    if isinstance(value, str):
        return target if value == source else value
    if isinstance(value, list):
        return [_replace_code(item, source, target) for item in value]
    if isinstance(value, dict):
        return {key: _replace_code(item, source, target) for key, item in value.items()}
    return value


def _replace_json(value: str | None, source: str, target: str, fallback: str) -> str:
    try:
        decoded = json.loads(value or fallback)
    except (TypeError, json.JSONDecodeError):
        return value or fallback
    return json.dumps(_replace_code(decoded, source, target), ensure_ascii=False)


def _replace_stage_columns(bind, table: str, columns: tuple[str, ...], source: str, target: str) -> None:
    for column in columns:
        bind.execute(
            sa.text(f"UPDATE {table} SET {column} = :target WHERE {column} = :source"),
            {"source": source, "target": target},
        )


def _replace_rule_targets(bind) -> None:
    rows = bind.execute(
        sa.text(
            "SELECT id, complete_targets_json, reject_targets_json, special_targets_json "
            "FROM workflow_stage_rules"
        )
    ).mappings().all()
    for row in rows:
        bind.execute(
            sa.text(
                "UPDATE workflow_stage_rules SET complete_targets_json = :complete, "
                "reject_targets_json = :reject, special_targets_json = :special WHERE id = :id"
            ),
            {
                "id": row["id"],
                "complete": _replace_json(row["complete_targets_json"], OLD_STAGE_CODE, NEW_STAGE_CODE, "[]"),
                "reject": _replace_json(row["reject_targets_json"], OLD_STAGE_CODE, NEW_STAGE_CODE, "[]"),
                "special": _replace_json(row["special_targets_json"], OLD_STAGE_CODE, NEW_STAGE_CODE, "{}"),
            },
        )


def _merge_workflow_rules(bind) -> None:
    target = bind.execute(
        sa.text("SELECT id FROM workflow_stage_rules WHERE stage_code = :stage_code"),
        {"stage_code": NEW_STAGE_CODE},
    ).scalar()
    source = bind.execute(
        sa.text("SELECT id FROM workflow_stage_rules WHERE stage_code = :stage_code"),
        {"stage_code": OLD_STAGE_CODE},
    ).scalar()
    if source is None:
        return

    if target is None:
        bind.execute(
            sa.text(
                "UPDATE workflow_stage_rules SET stage_code = :target, completion_modes = :modes, "
                "complete_targets_json = :targets WHERE id = :source"
            ),
            {
                "source": source,
                "target": NEW_STAGE_CODE,
                "modes": json.dumps(["manual"]),
                "targets": json.dumps(["pmc_production_plan_released"]),
            },
        )
        return

    assignees = bind.execute(
        sa.text("SELECT user_id FROM workflow_stage_rule_assignees WHERE stage_rule_id = :id"),
        {"id": source},
    ).scalars().all()
    for user_id in assignees:
        exists = bind.execute(
            sa.text(
                "SELECT 1 FROM workflow_stage_rule_assignees "
                "WHERE stage_rule_id = :id AND user_id = :user_id"
            ),
            {"id": target, "user_id": user_id},
        ).scalar()
        if not exists:
            bind.execute(
                sa.text(
                    "INSERT INTO workflow_stage_rule_assignees (stage_rule_id, user_id) "
                    "VALUES (:id, :user_id)"
                ),
                {"id": target, "user_id": user_id},
            )
    bind.execute(
        sa.text("DELETE FROM workflow_stage_rule_assignees WHERE stage_rule_id = :id"),
        {"id": source},
    )
    bind.execute(
        sa.text("DELETE FROM workflow_stage_rules WHERE id = :id"),
        {"id": source},
    )


def upgrade() -> None:
    bind = op.get_bind()
    tables = _tables(bind)

    if "erp_order_bindings" in tables:
        columns = {column["name"] for column in sa.inspect(bind).get_columns("erp_order_bindings")}
        if "material_ready_at" not in columns:
            op.add_column("erp_order_bindings", sa.Column("material_ready_at", sa.DateTime(), nullable=True))

    if "workflow_stage_rules" in tables:
        _replace_rule_targets(bind)
        _merge_workflow_rules(bind)

    if "orders" in tables:
        _replace_stage_columns(bind, "orders", ("current_stage_code",), OLD_STAGE_CODE, NEW_STAGE_CODE)
        bind.execute(
            sa.text("UPDATE orders SET current_node_id = 5 WHERE current_stage_code = :stage_code"),
            {"stage_code": OUTER_PACKAGING},
        )
    if "order_history" in tables:
        _replace_stage_columns(
            bind, "order_history", ("from_stage_code", "to_stage_code"), OLD_STAGE_CODE, NEW_STAGE_CODE,
        )
        bind.execute(
            sa.text("UPDATE order_history SET from_node = 5 WHERE from_stage_code = :stage_code"),
            {"stage_code": OUTER_PACKAGING},
        )
        bind.execute(
            sa.text("UPDATE order_history SET to_node = 5 WHERE to_stage_code = :stage_code"),
            {"stage_code": OUTER_PACKAGING},
        )
    if "stage_sla_snapshots" in tables:
        _replace_stage_columns(bind, "stage_sla_snapshots", ("stage_code",), OLD_STAGE_CODE, NEW_STAGE_CODE)
    if "stage_reminder_logs" in tables:
        _replace_stage_columns(bind, "stage_reminder_logs", ("stage_code",), OLD_STAGE_CODE, NEW_STAGE_CODE)
    if "stage_sla_rules" in tables:
        source_exists = bind.execute(
            sa.text("SELECT 1 FROM stage_sla_rules WHERE stage_code = :stage_code"),
            {"stage_code": OLD_STAGE_CODE},
        ).scalar()
        target_exists = bind.execute(
            sa.text("SELECT 1 FROM stage_sla_rules WHERE stage_code = :stage_code"),
            {"stage_code": NEW_STAGE_CODE},
        ).scalar()
        if source_exists and not target_exists:
            bind.execute(
                sa.text("UPDATE stage_sla_rules SET stage_code = :target WHERE stage_code = :source"),
                {"source": OLD_STAGE_CODE, "target": NEW_STAGE_CODE},
            )
        elif source_exists and target_exists:
            bind.execute(
                sa.text("DELETE FROM stage_sla_rules WHERE stage_code = :source"),
                {"source": OLD_STAGE_CODE},
            )


def downgrade() -> None:
    bind = op.get_bind()
    tables = _tables(bind)
    if "erp_order_bindings" in tables:
        columns = {column["name"] for column in sa.inspect(bind).get_columns("erp_order_bindings")}
        if "material_ready_at" in columns:
            op.drop_column("erp_order_bindings", "material_ready_at")
