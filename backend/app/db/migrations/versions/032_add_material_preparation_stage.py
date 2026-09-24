"""add PMC material preparation stage configuration"""

from __future__ import annotations

import json

from alembic import op
import sqlalchemy as sa


revision = "032_material_preparation_stage"
down_revision = "031_single_account_session"
branch_labels = None
depends_on = None


PMC_PRODUCTION_PLAN_RELEASED = "pmc_production_plan_released"
MATERIAL_PREPARATION = "material_preparation"
MATERIAL_PICKING = "material_picking"


def _decode_targets(value: str | None) -> list[str]:
    try:
        decoded = json.loads(value or "[]")
    except (TypeError, json.JSONDecodeError):
        return []
    return decoded if isinstance(decoded, list) and all(isinstance(item, str) for item in decoded) else []


def _default_user_id(bind: sa.Connection) -> int | None:
    return bind.execute(
        sa.text(
            "SELECT id FROM users "
            "WHERE is_active = 1 "
            "ORDER BY CASE WHEN role = 'admin' THEN 0 ELSE 1 END, id "
            "LIMIT 1"
        )
    ).scalar()


def _default_calendar_id(bind: sa.Connection) -> int | None:
    return bind.execute(
        sa.text(
            "SELECT id FROM work_calendars "
            "WHERE is_default = 1 AND is_active = 1 "
            "ORDER BY id LIMIT 1"
        )
    ).scalar()


def upgrade() -> None:
    bind = op.get_bind()
    old_rule = bind.execute(
        sa.text(
            "SELECT id, enabled, completion_modes, file_policy, requires_project_no, "
            "complete_targets_json, reject_targets_json, reject_targets_configured, "
            "special_targets_json, reminder_recipients_json, updated_by "
            "FROM workflow_stage_rules WHERE stage_code = :stage_code"
        ),
        {"stage_code": PMC_PRODUCTION_PLAN_RELEASED},
    ).mappings().first()
    new_rule = bind.execute(
        sa.text("SELECT id FROM workflow_stage_rules WHERE stage_code = :stage_code"),
        {"stage_code": MATERIAL_PREPARATION},
    ).mappings().first()

    if new_rule is None:
        source = old_rule or {}
        bind.execute(
            sa.text(
                "INSERT INTO workflow_stage_rules "
                "(stage_code, enabled, completion_modes, file_policy, requires_project_no, "
                "complete_targets_json, reject_targets_json, reject_targets_configured, "
                "special_targets_json, reminder_recipients_json, updated_by) "
                "VALUES (:stage_code, :enabled, :completion_modes, :file_policy, :requires_project_no, "
                ":complete_targets_json, :reject_targets_json, :reject_targets_configured, "
                ":special_targets_json, :reminder_recipients_json, :updated_by)"
            ),
            {
                "stage_code": MATERIAL_PREPARATION,
                "enabled": source.get("enabled", True),
                "completion_modes": source.get("completion_modes", "manual"),
                "file_policy": source.get("file_policy", "none"),
                "requires_project_no": False,
                "complete_targets_json": json.dumps([MATERIAL_PICKING]),
                "reject_targets_json": json.dumps([PMC_PRODUCTION_PLAN_RELEASED]),
                "reject_targets_configured": True,
                "special_targets_json": "{}",
                "reminder_recipients_json": source.get("reminder_recipients_json", "[]"),
                "updated_by": source.get("updated_by"),
            },
        )
        new_rule = bind.execute(
            sa.text("SELECT id FROM workflow_stage_rules WHERE stage_code = :stage_code"),
            {"stage_code": MATERIAL_PREPARATION},
        ).mappings().first()

    if old_rule is not None:
        for user_id in bind.execute(
            sa.text(
                "SELECT user_id FROM workflow_stage_rule_assignees "
                "WHERE stage_rule_id = :stage_rule_id"
            ),
            {"stage_rule_id": old_rule["id"]},
        ).scalars():
            exists = bind.execute(
                sa.text(
                    "SELECT 1 FROM workflow_stage_rule_assignees "
                    "WHERE stage_rule_id = :stage_rule_id AND user_id = :user_id"
                ),
                {"stage_rule_id": new_rule["id"], "user_id": user_id},
            ).scalar()
            if not exists:
                bind.execute(
                    sa.text(
                        "INSERT INTO workflow_stage_rule_assignees (stage_rule_id, user_id) "
                        "VALUES (:stage_rule_id, :user_id)"
                    ),
                    {"stage_rule_id": new_rule["id"], "user_id": user_id},
                )

        if set(_decode_targets(old_rule["complete_targets_json"])) == {MATERIAL_PICKING}:
            bind.execute(
                sa.text(
                    "UPDATE workflow_stage_rules SET complete_targets_json = :targets "
                    "WHERE id = :rule_id"
                ),
                {"targets": json.dumps([MATERIAL_PREPARATION]), "rule_id": old_rule["id"]},
            )

    old_sla = bind.execute(
        sa.text(
            "SELECT limit_minutes, calendar_mode, first_remind_minutes, overdue_repeat_minutes, "
            "recipient_types_json, department_id, calendar_id, updated_by "
            "FROM stage_sla_rules WHERE stage_code = :stage_code"
        ),
        {"stage_code": PMC_PRODUCTION_PLAN_RELEASED},
    ).mappings().first()
    new_sla_exists = bind.execute(
        sa.text("SELECT 1 FROM stage_sla_rules WHERE stage_code = :stage_code"),
        {"stage_code": MATERIAL_PREPARATION},
    ).scalar()
    if not new_sla_exists:
        source_sla = old_sla or {}
        updated_by = source_sla.get("updated_by") or _default_user_id(bind)
        if updated_by is not None:
            calendar_id = source_sla.get("calendar_id")
            if old_sla is None:
                calendar_id = _default_calendar_id(bind)
            bind.execute(
                sa.text(
                    "INSERT INTO stage_sla_rules "
                    "(stage_code, limit_minutes, calendar_mode, first_remind_minutes, "
                    "overdue_repeat_minutes, recipient_types_json, department_id, calendar_id, updated_by) "
                    "VALUES (:stage_code, :limit_minutes, :calendar_mode, :first_remind_minutes, "
                    ":overdue_repeat_minutes, :recipient_types_json, :department_id, :calendar_id, :updated_by)"
                ),
                {
                    "stage_code": MATERIAL_PREPARATION,
                    "limit_minutes": source_sla.get("limit_minutes", 480),
                    "calendar_mode": source_sla.get(
                        "calendar_mode", "working_day" if calendar_id is not None else "natural"
                    ),
                    "first_remind_minutes": source_sla.get("first_remind_minutes", 360),
                    "overdue_repeat_minutes": source_sla.get("overdue_repeat_minutes", 60),
                    "recipient_types_json": source_sla.get(
                        "recipient_types_json", json.dumps(["assignee"])
                    ),
                    "department_id": source_sla.get("department_id"),
                    "calendar_id": calendar_id,
                    "updated_by": updated_by,
                },
            )


def downgrade() -> None:
    bind = op.get_bind()
    old_rule = bind.execute(
        sa.text(
            "SELECT id, complete_targets_json FROM workflow_stage_rules "
            "WHERE stage_code = :stage_code"
        ),
        {"stage_code": PMC_PRODUCTION_PLAN_RELEASED},
    ).mappings().first()
    if old_rule is not None and set(_decode_targets(old_rule["complete_targets_json"])) == {MATERIAL_PREPARATION}:
        bind.execute(
            sa.text(
                "UPDATE workflow_stage_rules SET complete_targets_json = :targets "
                "WHERE id = :rule_id"
            ),
            {"targets": json.dumps([MATERIAL_PICKING]), "rule_id": old_rule["id"]},
        )

    new_rule_id = bind.execute(
        sa.text("SELECT id FROM workflow_stage_rules WHERE stage_code = :stage_code"),
        {"stage_code": MATERIAL_PREPARATION},
    ).scalar()
    if new_rule_id is not None:
        bind.execute(
            sa.text("DELETE FROM workflow_stage_rule_assignees WHERE stage_rule_id = :stage_rule_id"),
            {"stage_rule_id": new_rule_id},
        )
    bind.execute(
        sa.text("DELETE FROM stage_sla_rules WHERE stage_code = :stage_code"),
        {"stage_code": MATERIAL_PREPARATION},
    )
    bind.execute(
        sa.text("DELETE FROM workflow_stage_rules WHERE stage_code = :stage_code"),
        {"stage_code": MATERIAL_PREPARATION},
    )
