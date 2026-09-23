"""add versioned company and department working calendars"""

import json

from alembic import op
import sqlalchemy as sa


revision = "026_add_work_calendars"
down_revision = "025_add_personal_tasks"
branch_labels = None
depends_on = None


def _tables() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names())


def _columns(table: str) -> set[str]:
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table)}


def _default_periods(days: list[int]) -> str:
    return json.dumps({str(day): [["08:00", "12:00"], ["13:00", "18:00"]] for day in days}, ensure_ascii=False)


def upgrade() -> None:
    bind = op.get_bind()
    tables = _tables()
    if "work_calendars" not in tables:
        op.create_table(
            "work_calendars",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("code", sa.String(length=64), nullable=False),
            sa.Column("name", sa.String(length=128), nullable=False),
            sa.Column("schedule_type", sa.String(length=32), nullable=False, server_default="weekly"),
            sa.Column("timezone", sa.String(length=64), nullable=False, server_default="Asia/Shanghai"),
            sa.Column("anchor_date", sa.Date(), nullable=True),
            sa.Column("anchor_is_big_week", sa.Boolean(), nullable=True),
            sa.Column("weekly_periods_json", sa.Text(), nullable=False),
            sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.text("0")),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
            sa.Column("updated_by", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_work_calendars_updated_by"),
            sa.UniqueConstraint("code", name="uq_work_calendars_code"),
        )
        op.create_index("ix_work_calendars_code", "work_calendars", ["code"])

    tables = _tables()
    if "work_calendar_import_batches" not in tables:
        op.create_table(
            "work_calendar_import_batches",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("calendar_id", sa.Integer(), nullable=False),
            sa.Column("file_name", sa.String(length=255), nullable=False),
            sa.Column("status", sa.String(length=16), nullable=False, server_default="preview"),
            sa.Column("error_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("imported_by", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["calendar_id"], ["work_calendars.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["imported_by"], ["users.id"]),
        )
        op.create_index("ix_work_calendar_import_batches_calendar_id", "work_calendar_import_batches", ["calendar_id"])

    tables = _tables()
    if "work_calendar_exceptions" not in tables:
        op.create_table(
            "work_calendar_exceptions",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("calendar_id", sa.Integer(), nullable=False),
            sa.Column("exception_date", sa.Date(), nullable=False),
            sa.Column("exception_type", sa.String(length=32), nullable=False),
            sa.Column("periods_json", sa.Text(), nullable=False),
            sa.Column("source", sa.String(length=16), nullable=False, server_default="manual"),
            sa.Column("import_batch_id", sa.Integer(), nullable=True),
            sa.Column("description", sa.String(length=255), nullable=False, server_default=""),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
            sa.Column("updated_by", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["calendar_id"], ["work_calendars.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["import_batch_id"], ["work_calendar_import_batches.id"]),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"]),
            sa.UniqueConstraint("calendar_id", "exception_date", name="uq_work_calendar_exception_date"),
        )
        op.create_index("ix_work_calendar_exceptions_calendar_id", "work_calendar_exceptions", ["calendar_id"])

    tables = _tables()
    if "departments" not in tables:
        op.create_table(
            "departments",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("code", sa.String(length=64), nullable=False),
            sa.Column("name", sa.String(length=128), nullable=False),
            sa.Column("default_calendar_id", sa.Integer(), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.UniqueConstraint("code", name="uq_departments_code"),
        )
        op.create_index("ix_departments_code", "departments", ["code"])

    tables = _tables()
    if "stage_sla_snapshots" not in tables:
        op.create_table(
            "stage_sla_snapshots",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("order_id", sa.Integer(), nullable=False),
            sa.Column("stage_code", sa.String(length=64), nullable=False),
            sa.Column("entered_at", sa.DateTime(), nullable=False),
            sa.Column("limit_minutes", sa.Integer(), nullable=False),
            sa.Column("calendar_mode", sa.String(length=16), nullable=False),
            sa.Column("calendar_id", sa.Integer(), nullable=True),
            sa.Column("calendar_version", sa.Integer(), nullable=True),
            sa.Column("deadline_at", sa.DateTime(), nullable=False),
            sa.Column("first_remind_at", sa.DateTime(), nullable=True),
            sa.Column("overdue_repeat_minutes", sa.Integer(), nullable=True),
            sa.Column("recipient_types_json", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
            sa.UniqueConstraint("order_id", "stage_code", "entered_at", name="uq_stage_sla_snapshot"),
        )
        op.create_index("ix_stage_sla_snapshots_order_id", "stage_sla_snapshots", ["order_id"])

    user_columns = _columns("users")
    if "department_id" not in user_columns:
        if bind.dialect.name == "sqlite":
            with op.batch_alter_table("users", recreate="always") as batch:
                batch.add_column(sa.Column("department_id", sa.Integer(), nullable=True))
                batch.create_foreign_key("fk_users_department_id", "departments", ["department_id"], ["id"])
        else:
            op.add_column("users", sa.Column("department_id", sa.Integer(), nullable=True))
            op.create_foreign_key("fk_users_department_id", "users", "departments", ["department_id"], ["id"])

    sla_columns = _columns("stage_sla_rules")
    missing = {"department_id", "calendar_id"} - sla_columns
    if missing and bind.dialect.name == "sqlite":
        with op.batch_alter_table("stage_sla_rules", recreate="always") as batch:
            if "department_id" in missing:
                batch.add_column(sa.Column("department_id", sa.Integer(), nullable=True))
                batch.create_foreign_key("fk_stage_sla_department_id", "departments", ["department_id"], ["id"])
            if "calendar_id" in missing:
                batch.add_column(sa.Column("calendar_id", sa.Integer(), nullable=True))
                batch.create_foreign_key("fk_stage_sla_calendar_id", "work_calendars", ["calendar_id"], ["id"])
    elif missing:
        if "department_id" in missing:
            op.add_column("stage_sla_rules", sa.Column("department_id", sa.Integer(), nullable=True))
            op.create_foreign_key("fk_stage_sla_department_id", "stage_sla_rules", "departments", ["department_id"], ["id"])
        if "calendar_id" in missing:
            op.add_column("stage_sla_rules", sa.Column("calendar_id", sa.Integer(), nullable=True))
            op.create_foreign_key("fk_stage_sla_calendar_id", "stage_sla_rules", "work_calendars", ["calendar_id"], ["id"])

    existing_codes = {row[0] for row in bind.execute(sa.text("SELECT code FROM work_calendars"))}
    templates = [
        ("double_rest", "双休工作日历", "double_rest", _default_periods([0, 1, 2, 3, 4]), True),
        ("single_rest", "单休工作日历", "single_rest", _default_periods([0, 1, 2, 3, 4, 5]), False),
        ("big_small_week", "大小周工作日历", "big_small_week", _default_periods([0, 1, 2, 3, 4, 5]), False),
    ]
    for code, name, schedule_type, periods, is_default in templates:
        if code in existing_codes:
            continue
        bind.execute(
            sa.text(
                "INSERT INTO work_calendars "
                "(code, name, schedule_type, timezone, weekly_periods_json, version, is_default, is_active) "
                "VALUES (:code, :name, :schedule_type, 'Asia/Shanghai', :periods, 1, :is_default, 1)"
            ),
            {"code": code, "name": name, "schedule_type": schedule_type, "periods": periods, "is_default": is_default},
        )


def downgrade() -> None:
    bind = op.get_bind()
    tables = _tables()
    if "stage_sla_rules" in tables:
        foreign_keys = {fk.get("name") for fk in sa.inspect(bind).get_foreign_keys("stage_sla_rules")}
        if bind.dialect.name == "sqlite":
            with op.batch_alter_table("stage_sla_rules", recreate="always") as batch:
                if "fk_stage_sla_calendar_id" in foreign_keys:
                    batch.drop_constraint("fk_stage_sla_calendar_id", type_="foreignkey")
                if "fk_stage_sla_department_id" in foreign_keys:
                    batch.drop_constraint("fk_stage_sla_department_id", type_="foreignkey")
                for column in ("calendar_id", "department_id"):
                    if column in _columns("stage_sla_rules"):
                        batch.drop_column(column)
        else:
            for name in ("fk_stage_sla_calendar_id", "fk_stage_sla_department_id"):
                if name in foreign_keys:
                    op.drop_constraint(name, "stage_sla_rules", type_="foreignkey")
            for column in ("calendar_id", "department_id"):
                if column in _columns("stage_sla_rules"):
                    op.drop_column("stage_sla_rules", column)

    if "users" in tables and "department_id" in _columns("users"):
        foreign_keys = {fk.get("name") for fk in sa.inspect(bind).get_foreign_keys("users")}
        if bind.dialect.name == "sqlite":
            with op.batch_alter_table("users", recreate="always") as batch:
                if "fk_users_department_id" in foreign_keys:
                    batch.drop_constraint("fk_users_department_id", type_="foreignkey")
                batch.drop_column("department_id")
        else:
            if "fk_users_department_id" in foreign_keys:
                op.drop_constraint("fk_users_department_id", "users", type_="foreignkey")
            op.drop_column("users", "department_id")

    for table in ("stage_sla_snapshots", "work_calendar_exceptions", "work_calendar_import_batches", "departments", "work_calendars"):
        if table in _tables():
            op.drop_table(table)
