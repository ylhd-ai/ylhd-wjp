"""add Enterprise WeChat leader snapshots and reminder escalation settings"""

from alembic import op
import sqlalchemy as sa


revision = "037_stage_escalation"
down_revision = "036_merge_material_kitting_stage"
branch_labels = None
depends_on = None

_MANUAL_RECIPIENT_COLUMNS = (
    "second_manual_recipient_user_ids_json",
    "third_manual_recipient_user_ids_json",
)


def _rule_columns() -> dict[str, sa.Column]:
    return {
        "second_escalation_enabled": sa.Column("second_escalation_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        "second_escalation_delay_minutes": sa.Column("second_escalation_delay_minutes", sa.Integer(), nullable=False, server_default="60"),
        "second_recipient_mode": sa.Column("second_recipient_mode", sa.String(length=16), nullable=False, server_default="wecom_leader"),
        # MySQL does not allow a default value on TEXT. Add these columns as
        # nullable, backfill them, then tighten nullability in a dialect-safe
        # follow-up step.
        "second_manual_recipient_user_ids_json": sa.Column("second_manual_recipient_user_ids_json", sa.Text(), nullable=True),
        "third_escalation_enabled": sa.Column("third_escalation_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        "third_escalation_delay_minutes": sa.Column("third_escalation_delay_minutes", sa.Integer(), nullable=False, server_default="120"),
        "third_recipient_mode": sa.Column("third_recipient_mode", sa.String(length=16), nullable=False, server_default="wecom_leader"),
        "third_manual_recipient_user_ids_json": sa.Column("third_manual_recipient_user_ids_json", sa.Text(), nullable=True),
    }


def _columns(table: str) -> set[str]:
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table)}


def _add_columns(table: str, columns: dict[str, sa.Column]) -> None:
    existing = _columns(table)
    for name, column in columns.items():
        if name not in existing:
            op.add_column(table, column)


def _finalize_manual_recipient_columns(table: str) -> None:
    existing = _columns(table)
    bind = op.get_bind()
    for name in _MANUAL_RECIPIENT_COLUMNS:
        if name not in existing:
            continue
        bind.execute(sa.text(f"UPDATE {table} SET {name} = '[]' WHERE {name} IS NULL"))
        if bind.dialect.name != "sqlite":
            op.alter_column(table, name, existing_type=sa.Text(), nullable=False)


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if "users" in tables:
        _add_columns("users", {
            "is_leader_in_dept": sa.Column("is_leader_in_dept", sa.Boolean(), nullable=False, server_default=sa.false()),
        })
    if "wecom_user_leader_relations" not in tables:
        op.create_table(
            "wecom_user_leader_relations",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("employee_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("leader_wecom_userid", sa.String(length=64), nullable=False),
            sa.Column("leader_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("synced_at", sa.DateTime(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.UniqueConstraint("employee_user_id", "leader_wecom_userid", name="uq_wecom_employee_leader"),
        )
        op.create_index("ix_wecom_leader_relations_employee", "wecom_user_leader_relations", ["employee_user_id"])
        op.create_index("ix_wecom_leader_relations_leader", "wecom_user_leader_relations", ["leader_user_id"])
    if "reminder_escalation_settings" not in tables:
        op.create_table(
            "reminder_escalation_settings",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("second_delay_minutes", sa.Integer(), nullable=False, server_default="60"),
            sa.Column("third_delay_minutes", sa.Integer(), nullable=False, server_default="120"),
            sa.Column("updated_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
        bind.execute(sa.text(
            "INSERT INTO reminder_escalation_settings "
            "(id, second_delay_minutes, third_delay_minutes) VALUES (1, 60, 120)"
        ))
    if "stage_sla_rules" in tables:
        _add_columns("stage_sla_rules", _rule_columns())
        _finalize_manual_recipient_columns("stage_sla_rules")
    if "stage_sla_snapshots" in tables:
        _add_columns("stage_sla_snapshots", _rule_columns())
        _finalize_manual_recipient_columns("stage_sla_snapshots")
    if "stage_reminder_logs" in tables:
        _add_columns("stage_reminder_logs", {
            "escalation_level": sa.Column("escalation_level", sa.Integer(), nullable=False, server_default="1"),
            "recipient_source": sa.Column("recipient_source", sa.String(length=32), nullable=True),
            "skip_reason": sa.Column("skip_reason", sa.Text(), nullable=True),
        })


def downgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    for table, names in (
        ("stage_reminder_logs", ("skip_reason", "recipient_source", "escalation_level")),
        ("stage_sla_snapshots", tuple(_rule_columns())),
        ("stage_sla_rules", tuple(_rule_columns())),
        ("users", ("is_leader_in_dept",)),
    ):
        if table in tables:
            existing = _columns(table)
            for name in names:
                if name in existing:
                    op.drop_column(table, name)
    if "reminder_escalation_settings" in tables:
        op.drop_table("reminder_escalation_settings")
    if "wecom_user_leader_relations" in tables:
        op.drop_index("ix_wecom_leader_relations_leader", table_name="wecom_user_leader_relations")
        op.drop_index("ix_wecom_leader_relations_employee", table_name="wecom_user_leader_relations")
        op.drop_table("wecom_user_leader_relations")
