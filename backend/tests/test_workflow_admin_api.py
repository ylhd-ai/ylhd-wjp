"""Behaviour tests for the versioned workflow administration API."""
from __future__ import annotations

import inspect
import os
import unittest

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite://")

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.admin import routes, schemas
from app.developer import routes as developer_routes
from app.auth.middleware import require_admin
from app.auth.middleware import require_developer_admin
from app.auth.models import User
from app.db.session import Base
from app.orders.models import Order
from app.workflow.config_models import StageReminderLog


class WorkflowAdminApiTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with self.sessions() as db:
            admin = User(
                wecom_userid="workflow-api-admin",
                display_name="Workflow API Admin",
                password_hash="",
                role="admin",
            )
            db.add(admin)
            await db.commit()
            self.admin_id = admin.id
            developer = User(wecom_userid="workflow-api-developer", display_name="Developer", password_hash="", role="developer_admin")
            db.add(developer)
            await db.commit()
            self.developer_id = developer.id

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def _admin(self, db):
        return await db.get(User, self.admin_id)

    def test_every_new_admin_endpoint_requires_admin(self):
        endpoints = (
            routes.list_workflow_versions,
            routes.get_workflow_draft,
            routes.replace_workflow_draft_rules,
            routes.publish_workflow_draft,
            routes.get_workflow_version,
            routes.list_sla_rules,
            routes.update_sla_rule,
            routes.list_reminder_logs,
        )
        for endpoint in endpoints:
            dependencies = [
                parameter.default.dependency
                for parameter in inspect.signature(endpoint).parameters.values()
                if hasattr(parameter.default, "dependency")
            ]
            self.assertIn(require_admin, dependencies, endpoint.__name__)

    async def test_draft_can_be_read_replaced_published_and_listed(self):
        async with self.sessions() as db:
            admin = await self._admin(db)
            draft = await routes.get_workflow_draft(db=db, admin=admin)
            self.assertEqual("draft", draft.status)
            self.assertGreater(len(draft.rules), 20)
            self.assertTrue(draft.warnings, "默认规则包含待接入的 ERP 同步节点，应产生告警")

            first_rule = draft.rules[0]
            first_rule.complete_target_stage_codes = [draft.rules[1].stage_code]
            updated = await routes.replace_workflow_draft_rules(
                body=schemas.WorkflowDraftRulesUpdate(rules=draft.rules), db=db, admin=admin,
            )
            self.assertEqual(draft.id, updated.id)
            self.assertEqual(first_rule.complete_target_stage_codes, updated.rules[0].complete_target_stage_codes)

            published = await routes.publish_workflow_draft(db=db, admin=admin)
            self.assertEqual("published", published.status)
            self.assertTrue(published.warnings)
            versions = await routes.list_workflow_versions(db=db, admin=admin)
            self.assertEqual("published", versions[0].status)
            snapshot = await routes.get_workflow_version(published.id, db=db, admin=admin)
            self.assertEqual(published.id, snapshot.id)
            self.assertEqual(len(draft.rules), len(snapshot.rules))

    async def test_erp_config_is_readable_and_hides_credentials(self):
        async with self.sessions() as db:
            developer = await db.get(User, self.developer_id)
            status = await developer_routes.get_erp_config(db=db, developer=developer)
            self.assertIsInstance(status.erp_enabled, bool)
            self.assertGreater(status.material_sync_interval_minutes, 0)
            self.assertIsInstance(status.kingdee_configured, bool)
            payload = status.model_dump_json().lower()
            self.assertNotIn("password", payload)
            self.assertNotIn("username", payload)
            self.assertNotIn("acct", payload)

    async def test_sla_rules_are_global_and_reminder_logs_are_paginated(self):
        async with self.sessions() as db:
            admin = await self._admin(db)
            draft = await routes.get_workflow_draft(db=db, admin=admin)
            published = await routes.publish_workflow_draft(db=db, admin=admin)

            saved = await routes.update_sla_rule(
                "inquiry_start",
                schemas.StageSlaRuleUpdate(
                    limit_minutes=240,
                    calendar_mode="natural",
                    first_remind_minutes=180,
                    overdue_repeat_minutes=30,
                    recipient_types=["assignee", "creator"],
                ),
                db=db,
                admin=admin,
            )
            self.assertEqual(240, saved.limit_minutes)
            self.assertEqual(["assignee", "creator"], saved.recipient_types)
            rules = await routes.list_sla_rules(db=db, admin=admin)
            self.assertEqual(len(draft.rules), len(rules))

            order = Order(
                order_no="WORKFLOW-API-001",
                inquiry_no="XJ-WORKFLOW-API-001",
                customer_name="API Customer",
                current_node_id=1,
                current_stage_code="inquiry_start",
                status="in_progress",
                created_by=admin.id,
                workflow_version_id=published.id,
            )
            db.add(order)
            await db.flush()
            db.add(StageReminderLog(
                order_id=order.id,
                stage_code="inquiry_start",
                reminder_type="due",
                trigger_at=order.current_stage_entered_at,
                recipients_json='["assignee", "creator"]',
            ))
            await db.flush()

            page = await routes.list_reminder_logs(page=1, page_size=10, db=db, admin=admin)
            self.assertEqual(1, page.total)
            self.assertEqual("XJ-WORKFLOW-API-001", page.items[0].inquiry_no)
            self.assertEqual(["assignee", "creator"], page.items[0].recipients)

    async def test_wecom_status_is_pending_and_never_exposes_secrets(self):
        async with self.sessions() as db:
            developer = await db.get(User, self.developer_id)
            status = await developer_routes.get_wecom_status(developer=developer)
            self.assertEqual("pending", status.integration_state)
            self.assertTrue(status.trusted_domain_required)
            self.assertTrue(status.https_required)
            self.assertEqual("/api/auth/wecom/callback", status.callback_path)
            self.assertNotIn("secret", status.model_dump_json().lower())

    async def test_user_endpoints_expose_assigned_stage_codes_from_published_version(self):
        from app.admin.models import AdminAuditLog

        async with self.sessions() as db:
            admin = await self._admin(db)
            draft = await routes.get_workflow_draft(db=db, admin=admin)
            target_rule = next(rule for rule in draft.rules if rule.stage_code == "inquiry_start")
            target_rule.assignee_user_ids = [admin.id]
            await routes.replace_workflow_draft_rules(
                body=schemas.WorkflowDraftRulesUpdate(rules=draft.rules), db=db, admin=admin,
            )
            await routes.publish_workflow_draft(db=db, admin=admin)

            users = await routes.list_users(db=db, current_user=admin)
            me = next(user for user in users if user.id == admin.id)
            self.assertIn("inquiry_start", me.assigned_stage_codes)

            updated = await routes.update_user(
                admin.id, schemas.AdminUserUpdate(can_create_orders=False), db=db, current_user=admin,
            )
            self.assertIn("inquiry_start", updated.assigned_stage_codes)

            audit_rows = (await db.execute(select(AdminAuditLog))).scalars().all()
            actions = {row.action for row in audit_rows}
            self.assertIn("user_update", actions)
            self.assertIn("workflow_publish", actions)

    async def test_sla_rule_update_writes_audit_record(self):
        from app.admin.models import AdminAuditLog

        async with self.sessions() as db:
            admin = await self._admin(db)
            await routes.get_workflow_draft(db=db, admin=admin)
            await routes.publish_workflow_draft(db=db, admin=admin)
            await routes.update_sla_rule(
                "inquiry_start",
                schemas.StageSlaRuleUpdate(
                    limit_minutes=120,
                    calendar_mode="natural",
                    first_remind_minutes=60,
                    overdue_repeat_minutes=30,
                    recipient_types=["assignee"],
                ),
                db=db,
                admin=admin,
            )
            audit_rows = (await db.execute(select(AdminAuditLog).where(AdminAuditLog.action == "sla_rule_update"))).scalars().all()
            self.assertEqual(1, len(audit_rows))
            self.assertEqual("stage:inquiry_start", audit_rows[0].target)
            self.assertIn("before", audit_rows[0].detail_json)

    def test_order_detail_response_includes_configured_target_fields(self):
        from app.orders import routes as order_routes

        source = inspect.getsource(order_routes.get_order)
        self.assertIn("completion_target_stage_codes", source)
        self.assertIn("reject_target_stage_codes", source)
        self.assertIn("can_upload_files", source)
        self.assertIn("workflow_version_no", source)
