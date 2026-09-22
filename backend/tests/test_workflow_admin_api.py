"""Behaviour tests for node-level workflow administration API."""
from __future__ import annotations

import inspect
import json
import os
import unittest

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite://")

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.admin import routes, schemas
from app.admin.models import AdminAuditLog
from app.auth.middleware import require_admin
from app.auth.models import User
from app.db.session import Base
from app.developer import routes as developer_routes
from app.orders.models import Order
from app.workflow.config_models import StageReminderLog


class WorkflowAdminApiTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with self.sessions() as db:
            admin = User(wecom_userid="workflow-api-admin", display_name="Workflow API Admin", password_hash="", role="admin")
            developer = User(wecom_userid="workflow-api-developer", display_name="Developer", password_hash="", role="developer_admin")
            db.add_all([admin, developer])
            await db.commit()
            self.admin_id = admin.id
            self.developer_id = developer.id

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def _admin(self, db):
        return await db.get(User, self.admin_id)

    def test_node_config_endpoints_require_admin(self):
        for endpoint in (routes.list_stage_configs, routes.update_stage_config, routes.list_sla_rules, routes.update_sla_rule, routes.list_reminder_logs):
            dependencies = [parameter.default.dependency for parameter in inspect.signature(endpoint).parameters.values() if hasattr(parameter.default, "dependency")]
            self.assertIn(require_admin, dependencies, endpoint.__name__)

    async def test_stage_config_can_be_read_and_saved_independently(self):
        async with self.sessions() as db:
            admin = await self._admin(db)
            configs = await routes.list_stage_configs(db=db, admin=admin)
            self.assertGreater(len(configs), 20)
            first = configs[0]
            self.assertNotIn("reminder_recipients", first.model_dump())
            self.assertEqual("Workflow API Admin", first.updated_by_name)
            self.assertIsNotNone(first.updated_at)
            first.complete_target_stage_codes = [configs[1].stage_code]
            updated = await routes.update_stage_config(first.stage_code, schemas.WorkflowStageRuleIn(**first.model_dump()), db=db, admin=admin)
            self.assertEqual(first.complete_target_stage_codes, updated.complete_target_stage_codes)
            self.assertEqual("Workflow API Admin", updated.updated_by_name)

    async def test_erp_config_is_readable_and_hides_credentials(self):
        async with self.sessions() as db:
            developer = await db.get(User, self.developer_id)
            status = await developer_routes.get_erp_config(db=db, developer=developer)
            payload = status.model_dump_json().lower()
            self.assertIsInstance(status.erp_enabled, bool)
            self.assertNotIn("password", payload)
            self.assertNotIn("username", payload)
            self.assertNotIn("acct", payload)

    async def test_sla_rules_are_global_and_reminder_logs_are_paginated(self):
        async with self.sessions() as db:
            admin = await self._admin(db)
            configs = await routes.list_stage_configs(db=db, admin=admin)
            saved = await routes.update_sla_rule("inquiry_start", schemas.StageSlaRuleUpdate(limit_minutes=240, calendar_mode="natural", first_remind_minutes=180, overdue_repeat_minutes=30, recipient_types=["assignee", "creator"]), db=db, admin=admin)
            self.assertEqual(240, saved.limit_minutes)
            self.assertEqual(len(configs), len(await routes.list_sla_rules(db=db, admin=admin)))
            order = Order(order_no="WORKFLOW-API-001", inquiry_no="XJ-WORKFLOW-API-001", customer_name="API Customer", current_node_id=1, current_stage_code="inquiry_start", status="in_progress", created_by=admin.id)
            db.add(order)
            await db.flush()
            db.add(StageReminderLog(order_id=order.id, stage_code="inquiry_start", reminder_type="overdue", trigger_at=order.current_stage_entered_at, recipients_json='["assignee", "creator"]'))
            await db.flush()
            page = await routes.list_reminder_logs(page=1, page_size=10, db=db, admin=admin)
            self.assertEqual(1, page.total)
            self.assertEqual(["assignee", "creator"], page.items[0].recipients)

    async def test_reminder_logs_only_return_overdue_rows_with_business_context(self):
        async with self.sessions() as db:
            admin = await self._admin(db)
            configs = await routes.list_stage_configs(db=db, admin=admin)
            target = next(rule for rule in configs if rule.stage_code == "inquiry_start")
            target.assignee_user_ids = [admin.id]
            await routes.update_stage_config(target.stage_code, schemas.WorkflowStageRuleIn(**target.model_dump()), db=db, admin=admin)
            order = Order(
                order_no="WORKFLOW-API-002",
                inquiry_no="XJ-WORKFLOW-API-002",
                project_no="立项-002",
                customer_name="API Customer",
                current_node_id=1,
                current_stage_code="inquiry_start",
                status="in_progress",
                created_by=admin.id,
            )
            db.add(order)
            await db.flush()
            from datetime import datetime

            deadline = datetime(2026, 9, 22, 9, 0, 0)
            db.add_all([
                StageReminderLog(
                    order_id=order.id,
                    stage_code="inquiry_start",
                    reminder_type="due",
                    trigger_at=deadline,
                    deadline_at=deadline,
                    assignee_user_ids_json=json.dumps([admin.id]),
                    recipients_json='["workflow-api-admin"]',
                ),
                StageReminderLog(
                    order_id=order.id,
                    stage_code="inquiry_start",
                    reminder_type="overdue",
                    trigger_at=datetime(2026, 9, 22, 10, 0, 0),
                    deadline_at=deadline,
                    assignee_user_ids_json=json.dumps([admin.id]),
                    recipients_json='["workflow-api-admin"]',
                ),
            ])
            await db.flush()

            page = await routes.list_reminder_logs(page=1, page_size=10, db=db, admin=admin)
            self.assertEqual(1, page.total)
            item = page.items[0]
            self.assertEqual("立项-002", item.project_no)
            self.assertEqual("询案阶段", item.phase_name)
            self.assertEqual("询案发起", item.stage_name)
            self.assertEqual(["Workflow API Admin"], item.assignees)
            self.assertEqual(deadline, item.deadline_at)
            self.assertEqual(datetime(2026, 9, 22, 10, 0, 0), item.trigger_at)

    async def test_wecom_status_is_pending_and_never_exposes_secrets(self):
        async with self.sessions() as db:
            developer = await db.get(User, self.developer_id)
            status = await developer_routes.get_wecom_status(developer=developer)
            self.assertEqual("pending", status.integration_state)
            self.assertNotIn("secret", status.model_dump_json().lower())

    async def test_user_endpoints_expose_assigned_stage_codes_from_current_configs(self):
        async with self.sessions() as db:
            admin = await self._admin(db)
            configs = await routes.list_stage_configs(db=db, admin=admin)
            target = next(rule for rule in configs if rule.stage_code == "inquiry_start")
            target.assignee_user_ids = [admin.id]
            await routes.update_stage_config(target.stage_code, schemas.WorkflowStageRuleIn(**target.model_dump()), db=db, admin=admin)
            users = await routes.list_users(db=db, current_user=admin)
            self.assertIn("inquiry_start", next(user for user in users if user.id == admin.id).assigned_stage_codes)
            audit_rows = (await db.execute(select(AdminAuditLog))).scalars().all()
            self.assertIn("workflow_stage_update", {row.action for row in audit_rows})

    async def test_sla_rule_update_writes_audit_record(self):
        async with self.sessions() as db:
            admin = await self._admin(db)
            await routes.update_sla_rule("inquiry_start", schemas.StageSlaRuleUpdate(limit_minutes=120, calendar_mode="natural", first_remind_minutes=60, overdue_repeat_minutes=30, recipient_types=["assignee"]), db=db, admin=admin)
            audit_rows = (await db.execute(select(AdminAuditLog).where(AdminAuditLog.action == "sla_rule_update"))).scalars().all()
            self.assertEqual(1, len(audit_rows))

    def test_order_detail_response_includes_current_node_fields(self):
        from app.orders import routes as order_routes
        source = inspect.getsource(order_routes.get_order)
        self.assertIn("completion_target_stage_codes", source)
        self.assertIn("reject_target_stage_codes", source)
        self.assertIn("can_upload_files", source)
        self.assertNotIn("workflow_version_no", source)


if __name__ == "__main__":
    unittest.main()
