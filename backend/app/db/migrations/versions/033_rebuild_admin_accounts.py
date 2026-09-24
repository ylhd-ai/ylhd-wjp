"""rebuild the business administrator accounts"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "033_rebuild_admin_accounts"
down_revision = "032_material_preparation_stage"
branch_labels = None
depends_on = None


# This is the bcrypt hash for the requested initial password. The plaintext is
# intentionally not stored in the migration.
ADMIN_PASSWORD_HASH = "$2b$12$I7pz9qpj84x.2900IvIrougrzrxskhhiyeCmFSuK7.qZnboxhHIuu"
ADMIN_USER_IDS = ("admin1", "admin2", "admin3")
REMOVE_USER_IDS = ("mc", "pc", "ywzg", "gczg", "gyzg", "zczg", "cgzg", "pzzg")

# These tables contain history or ownership data. Refusing to delete an
# account that is still referenced keeps the migration from silently losing
# the meaning of existing records.
PROTECTED_REFERENCES = (
    ("dashboard_activity", "operator_id"),
    ("erp_order_bindings", "bound_by"),
    ("inquiry_file_events", "operator_id"),
    ("inquiry_file_versions", "saved_by"),
    ("inquiry_files", "uploaded_by"),
    ("order_archives", "archived_by"),
    ("order_history", "operator_id"),
    ("orders", "created_by"),
    ("personal_tasks", "owner_id"),
    ("stage_sla_rules", "updated_by"),
    ("work_calendar_exceptions", "updated_by"),
    ("work_calendar_import_batches", "imported_by"),
    ("work_calendars", "updated_by"),
    ("workflow_stage_rules", "updated_by"),
)


def _user(bind: sa.Connection, wecom_userid: str):
    return bind.execute(
        sa.text(
            "SELECT id, department_id, can_create_orders "
            "FROM users WHERE wecom_userid = :wecom_userid"
        ),
        {"wecom_userid": wecom_userid},
    ).mappings().first()


def _execute_in(bind: sa.Connection, statement: str, user_ids: tuple[int | str, ...]):
    return bind.execute(
        sa.text(statement).bindparams(sa.bindparam("user_ids", expanding=True)),
        {"user_ids": user_ids},
    )


def _ensure_admin(bind: sa.Connection, wecom_userid: str, source) -> int:
    existing = _user(bind, wecom_userid)
    values = {
        "wecom_userid": wecom_userid,
        "display_name": wecom_userid,
        "password_hash": ADMIN_PASSWORD_HASH,
        "role": "admin",
        "is_active": True,
        "can_create_orders": source["can_create_orders"] if source is not None else True,
        "wecom_status": 1,
        "department_id": source["department_id"] if source is not None else None,
    }
    if existing is None:
        bind.execute(
            sa.text(
                "INSERT INTO users "
                "(wecom_userid, display_name, password_hash, role, is_active, "
                "can_create_orders, wecom_status, department_id) "
                "VALUES (:wecom_userid, :display_name, :password_hash, :role, :is_active, "
                ":can_create_orders, :wecom_status, :department_id)"
            ),
            values,
        )
        return _user(bind, wecom_userid)["id"]

    bind.execute(
        sa.text(
            "UPDATE users SET display_name = :display_name, password_hash = :password_hash, "
            "role = :role, is_active = :is_active, can_create_orders = :can_create_orders, "
            "wecom_status = :wecom_status, department_id = :department_id, "
            "active_session_id = NULL, active_session_expires_at = NULL, "
            "active_session_last_seen_at = NULL WHERE id = :id"
        ),
        {**values, "id": existing["id"]},
    )
    return existing["id"]


def _copy_stage_assignments(bind: sa.Connection, source_id: int, target_id: int) -> None:
    bind.execute(
        sa.text(
            "INSERT INTO workflow_stage_rule_assignees (stage_rule_id, user_id) "
            "SELECT source.stage_rule_id, :target_id "
            "FROM workflow_stage_rule_assignees AS source "
            "WHERE source.user_id = :source_id "
            "AND NOT EXISTS ("
            "  SELECT 1 FROM workflow_stage_rule_assignees AS existing "
            "  WHERE existing.stage_rule_id = source.stage_rule_id AND existing.user_id = :target_id"
            ")"
        ),
        {"source_id": source_id, "target_id": target_id},
    )
    bind.execute(
        sa.text(
            "INSERT INTO order_stage_assignees (stage_code, user_id) "
            "SELECT source.stage_code, :target_id FROM order_stage_assignees AS source "
            "WHERE source.user_id = :source_id "
            "AND NOT EXISTS ("
            "  SELECT 1 FROM order_stage_assignees AS existing "
            "  WHERE existing.stage_code = source.stage_code AND existing.user_id = :target_id"
            ")"
        ),
        {"source_id": source_id, "target_id": target_id},
    )


def upgrade() -> None:
    bind = op.get_bind()
    removable_ids = _execute_in(
        bind,
        "SELECT id FROM users WHERE wecom_userid IN :user_ids",
        tuple(REMOVE_USER_IDS),
    ).scalars().all()
    if removable_ids:
        for table, column in PROTECTED_REFERENCES:
            count = _execute_in(
                bind,
                f"SELECT COUNT(*) FROM {table} WHERE {column} IN :user_ids",
                tuple(removable_ids),
            ).scalar()
            if count:
                raise RuntimeError(
                    f"cannot physically remove users: {table}.{column} has {count} references"
                )

    legacy_admin = _user(bind, "admin")
    renamed_admin = _user(bind, "admin1")
    if legacy_admin is not None and renamed_admin is not None and legacy_admin["id"] != renamed_admin["id"]:
        raise RuntimeError("both admin and admin1 already exist; refusing to merge accounts automatically")
    if legacy_admin is not None and renamed_admin is None:
        bind.execute(
            sa.text(
                "UPDATE users SET wecom_userid = 'admin1', display_name = 'admin1', "
                "password_hash = :password_hash, role = 'admin', is_active = 1, "
                "wecom_status = 1, active_session_id = NULL, "
                "active_session_expires_at = NULL, active_session_last_seen_at = NULL "
                "WHERE id = :id"
            ),
            {"password_hash": ADMIN_PASSWORD_HASH, "id": legacy_admin["id"]},
        )
        renamed_admin = _user(bind, "admin1")
    source_admin = renamed_admin or legacy_admin
    admin1_id = _ensure_admin(bind, "admin1", source_admin)
    if legacy_admin is not None and legacy_admin["id"] == admin1_id:
        bind.execute(
            sa.text("UPDATE users SET wecom_userid = 'admin1' WHERE id = :id"),
            {"id": admin1_id},
        )

    for wecom_userid in ("admin2", "admin3"):
        account_id = _ensure_admin(bind, wecom_userid, source_admin)
        _copy_stage_assignments(bind, admin1_id, account_id)

    if removable_ids:
        _execute_in(bind, "DELETE FROM workflow_stage_rule_assignees WHERE user_id IN :user_ids", tuple(removable_ids))
        _execute_in(bind, "DELETE FROM order_stage_assignees WHERE user_id IN :user_ids", tuple(removable_ids))
        _execute_in(bind, "DELETE FROM users WHERE id IN :user_ids", tuple(removable_ids))


def downgrade() -> None:
    bind = op.get_bind()
    admin1 = _user(bind, "admin1")
    if admin1 is None:
        return
    for wecom_userid in ("admin2", "admin3"):
        account = _user(bind, wecom_userid)
        if account is not None:
            bind.execute(
                sa.text("DELETE FROM workflow_stage_rule_assignees WHERE user_id = :user_id"),
                {"user_id": account["id"]},
            )
            bind.execute(
                sa.text("DELETE FROM order_stage_assignees WHERE user_id = :user_id"),
                {"user_id": account["id"]},
            )
            bind.execute(sa.text("DELETE FROM users WHERE id = :user_id"), {"user_id": account["id"]})
    bind.execute(
        sa.text(
            "UPDATE users SET wecom_userid = 'admin', display_name = '管理员' "
            "WHERE id = :id"
        ),
        {"id": admin1["id"]},
    )
