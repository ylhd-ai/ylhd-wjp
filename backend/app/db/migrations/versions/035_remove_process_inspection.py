"""remove process inspection and retain finished-product sampling"""

from __future__ import annotations

import json

from alembic import op
import sqlalchemy as sa


revision = "035_remove_process_inspection"
down_revision = "034_add_wecom_event_logs"
branch_labels = None
depends_on = None


WIP_INSPECTION = "wip_inspection"
FQC_SAMPLING = "fqc_sampling"
PRODUCT_MANUFACTURING = "product_manufacturing"
INNER_PACKAGING = "inner_packaging"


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


def _replace_csv(value: str | None, source: str, target: str) -> str:
    return ",".join(target if item == source else item for item in (value or "").split(",") if item)


def _decode_list(value: str | None) -> list[str]:
    try:
        decoded = json.loads(value or "[]")
    except (TypeError, json.JSONDecodeError):
        return []
    return decoded if isinstance(decoded, list) and all(isinstance(item, str) for item in decoded) else []


def _merge_assignees(bind: sa.Connection, table: str, source_column: str, target_column: str) -> None:
    source_users = bind.execute(
        sa.text(f"SELECT user_id FROM {table} WHERE {source_column} = :source"),
        {"source": WIP_INSPECTION},
    ).scalars()
    for user_id in source_users:
        exists = bind.execute(
            sa.text(
                f"SELECT 1 FROM {table} WHERE {target_column} = :target AND user_id = :user_id"
            ),
            {"target": FQC_SAMPLING, "user_id": user_id},
        ).scalar()
        if not exists:
            bind.execute(
                sa.text(f"INSERT INTO {table} ({target_column}, user_id) VALUES (:target, :user_id)"),
                {"target": FQC_SAMPLING, "user_id": user_id},
            )


def _table_names(bind: sa.Connection) -> set[str]:
    return set(sa.inspect(bind).get_table_names())


def upgrade() -> None:
    bind = op.get_bind()
    tables = _table_names(bind)

    if "workflow_stage_rules" in tables:
        fqc_rule = bind.execute(
            sa.text("SELECT id FROM workflow_stage_rules WHERE stage_code = :stage_code"),
            {"stage_code": FQC_SAMPLING},
        ).mappings().first()
        wip_rule = bind.execute(
            sa.text("SELECT id FROM workflow_stage_rules WHERE stage_code = :stage_code"),
            {"stage_code": WIP_INSPECTION},
        ).mappings().first()

        if fqc_rule is None and wip_rule is not None:
            wip_targets = bind.execute(
                sa.text("SELECT complete_targets_json FROM workflow_stage_rules WHERE id = :rule_id"),
                {"rule_id": wip_rule["id"]},
            ).scalar()
            bind.execute(
                sa.text("UPDATE workflow_stage_rules SET stage_code = :fqc_sampling WHERE id = :rule_id"),
                {"fqc_sampling": FQC_SAMPLING, "rule_id": wip_rule["id"]},
            )
            if _decode_list(wip_targets) == [FQC_SAMPLING]:
                bind.execute(
                    sa.text(
                        "UPDATE workflow_stage_rules SET complete_targets_json = :targets WHERE id = :rule_id"
                    ),
                    {"targets": json.dumps([INNER_PACKAGING]), "rule_id": wip_rule["id"]},
                )
            fqc_rule = {"id": wip_rule["id"]}
            wip_rule = None

        if fqc_rule is not None and wip_rule is not None and "workflow_stage_rule_assignees" in tables:
            for user_id in bind.execute(
                sa.text("SELECT user_id FROM workflow_stage_rule_assignees WHERE stage_rule_id = :rule_id"),
                {"rule_id": wip_rule["id"]},
            ).scalars():
                exists = bind.execute(
                    sa.text(
                        "SELECT 1 FROM workflow_stage_rule_assignees "
                        "WHERE stage_rule_id = :rule_id AND user_id = :user_id"
                    ),
                    {"rule_id": fqc_rule["id"], "user_id": user_id},
                ).scalar()
                if not exists:
                    bind.execute(
                        sa.text(
                            "INSERT INTO workflow_stage_rule_assignees (stage_rule_id, user_id) "
                            "VALUES (:rule_id, :user_id)"
                        ),
                        {"rule_id": fqc_rule["id"], "user_id": user_id},
                    )

        for rule in bind.execute(
            sa.text(
                "SELECT id, complete_targets_json, reject_targets_json, special_targets_json "
                "FROM workflow_stage_rules WHERE stage_code <> :stage_code"
            ),
            {"stage_code": WIP_INSPECTION},
        ).mappings():
            complete = _replace_json(rule["complete_targets_json"], WIP_INSPECTION, FQC_SAMPLING, "[]")
            reject = _replace_json(rule["reject_targets_json"], WIP_INSPECTION, FQC_SAMPLING, "[]")
            special = _replace_json(rule["special_targets_json"], WIP_INSPECTION, FQC_SAMPLING, "{}")
            bind.execute(
                sa.text(
                    "UPDATE workflow_stage_rules SET complete_targets_json = :complete, "
                    "reject_targets_json = :reject, special_targets_json = :special WHERE id = :rule_id"
                ),
                {"complete": complete, "reject": reject, "special": special, "rule_id": rule["id"]},
            )

        if wip_rule is not None:
            if "workflow_stage_rule_assignees" in tables:
                bind.execute(
                    sa.text("DELETE FROM workflow_stage_rule_assignees WHERE stage_rule_id = :rule_id"),
                    {"rule_id": wip_rule["id"]},
                )
            bind.execute(
                sa.text("DELETE FROM workflow_stage_rules WHERE id = :rule_id"),
                {"rule_id": wip_rule["id"]},
            )

    if "order_stage_assignees" in tables:
        _merge_assignees(bind, "order_stage_assignees", "stage_code", "stage_code")
        bind.execute(
            sa.text("DELETE FROM order_stage_assignees WHERE stage_code = :stage_code"),
            {"stage_code": WIP_INSPECTION},
        )

    if "order_stage_configs" in tables:
        fqc_config = bind.execute(
            sa.text("SELECT id FROM order_stage_configs WHERE stage_code = :stage_code"),
            {"stage_code": FQC_SAMPLING},
        ).scalar()
        wip_config = bind.execute(
            sa.text("SELECT id FROM order_stage_configs WHERE stage_code = :stage_code"),
            {"stage_code": WIP_INSPECTION},
        ).scalar()
        if fqc_config is None and wip_config is not None:
            bind.execute(
                sa.text("UPDATE order_stage_configs SET stage_code = :fqc_sampling WHERE id = :config_id"),
                {"fqc_sampling": FQC_SAMPLING, "config_id": wip_config},
            )
        elif wip_config is not None:
            bind.execute(
                sa.text("DELETE FROM order_stage_configs WHERE id = :config_id"),
                {"config_id": wip_config},
            )
        for config in bind.execute(
            sa.text(
                "SELECT id, allowed_return_stage_codes, allowed_skip_stage_codes "
                "FROM order_stage_configs WHERE stage_code <> :stage_code"
            ),
            {"stage_code": WIP_INSPECTION},
        ).mappings():
            bind.execute(
                sa.text(
                    "UPDATE order_stage_configs SET allowed_return_stage_codes = :returns, "
                    "allowed_skip_stage_codes = :skips WHERE id = :config_id"
                ),
                {
                    "returns": _replace_csv(config["allowed_return_stage_codes"], WIP_INSPECTION, FQC_SAMPLING),
                    "skips": _replace_csv(config["allowed_skip_stage_codes"], WIP_INSPECTION, FQC_SAMPLING),
                    "config_id": config["id"],
                },
            )

    if "stage_sla_rules" in tables:
        fqc_sla = bind.execute(
            sa.text("SELECT 1 FROM stage_sla_rules WHERE stage_code = :stage_code"),
            {"stage_code": FQC_SAMPLING},
        ).scalar()
        if fqc_sla:
            bind.execute(
                sa.text("DELETE FROM stage_sla_rules WHERE stage_code = :stage_code"),
                {"stage_code": WIP_INSPECTION},
            )
        else:
            bind.execute(
                sa.text("UPDATE stage_sla_rules SET stage_code = :fqc_sampling WHERE stage_code = :wip_inspection"),
                {"fqc_sampling": FQC_SAMPLING, "wip_inspection": WIP_INSPECTION},
            )

    if "orders" in tables:
        if "order_stage_sla_snapshots" in tables:
            bind.execute(
                sa.text(
                    "UPDATE order_stage_sla_snapshots SET stage_code = :fqc_sampling "
                    "WHERE stage_code = :wip_inspection AND order_id IN "
                    "(SELECT id FROM orders WHERE current_stage_code = :wip_inspection)"
                ),
                {"fqc_sampling": FQC_SAMPLING, "wip_inspection": WIP_INSPECTION},
            )
        bind.execute(
            sa.text(
                "UPDATE orders SET current_stage_code = :fqc_sampling "
                "WHERE current_stage_code = :wip_inspection"
            ),
            {"fqc_sampling": FQC_SAMPLING, "wip_inspection": WIP_INSPECTION},
        )


def downgrade() -> None:
    bind = op.get_bind()
    tables = _table_names(bind)

    if "workflow_stage_rules" in tables:
        exists = bind.execute(
            sa.text("SELECT 1 FROM workflow_stage_rules WHERE stage_code = :stage_code"),
            {"stage_code": WIP_INSPECTION},
        ).scalar()
        if not exists:
            bind.execute(
                sa.text(
                    "INSERT INTO workflow_stage_rules "
                    "(stage_code, enabled, completion_modes, file_policy, requires_project_no, "
                    "complete_targets_json, reject_targets_json, reject_targets_configured, "
                    "special_targets_json, reminder_recipients_json) "
                    "VALUES (:stage_code, 1, 'manual', 'none', 0, :complete_targets, "
                    ":reject_targets, 1, '{}', '[]')"
                ),
                {
                    "stage_code": WIP_INSPECTION,
                    "complete_targets": json.dumps([FQC_SAMPLING]),
                    "reject_targets": json.dumps([PRODUCT_MANUFACTURING]),
                },
            )
        for rule in bind.execute(
            sa.text(
                "SELECT id, complete_targets_json FROM workflow_stage_rules "
                "WHERE stage_code = :stage_code"
            ),
            {"stage_code": PRODUCT_MANUFACTURING},
        ).mappings():
            if _replace_json(rule["complete_targets_json"], FQC_SAMPLING, WIP_INSPECTION, "[]") != rule["complete_targets_json"]:
                bind.execute(
                    sa.text("UPDATE workflow_stage_rules SET complete_targets_json = :targets WHERE id = :rule_id"),
                    {
                        "targets": _replace_json(rule["complete_targets_json"], FQC_SAMPLING, WIP_INSPECTION, "[]"),
                        "rule_id": rule["id"],
                    },
                )

    if "stage_sla_rules" in tables:
        has_wip_sla = bind.execute(
            sa.text("SELECT 1 FROM stage_sla_rules WHERE stage_code = :stage_code"),
            {"stage_code": WIP_INSPECTION},
        ).scalar()
        if not has_wip_sla:
            fqc_sla = bind.execute(
                sa.text("SELECT * FROM stage_sla_rules WHERE stage_code = :stage_code"),
                {"stage_code": FQC_SAMPLING},
            ).mappings().first()
            if fqc_sla is not None:
                values = {key: value for key, value in dict(fqc_sla).items() if key != "stage_code"}
                bind.execute(
                    sa.text(
                        "INSERT INTO stage_sla_rules "
                        "(stage_code, limit_minutes, calendar_mode, first_remind_minutes, "
                        "overdue_repeat_minutes, recipient_types_json, department_id, calendar_id, updated_by) "
                        "VALUES (:stage_code, :limit_minutes, :calendar_mode, :first_remind_minutes, "
                        ":overdue_repeat_minutes, :recipient_types_json, :department_id, :calendar_id, :updated_by)"
                    ),
                    {"stage_code": WIP_INSPECTION, **values},
                )
