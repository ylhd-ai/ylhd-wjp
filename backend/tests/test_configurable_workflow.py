"""Tests for node-level workflow configuration persistence."""
import os
import unittest
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.auth.models import User
from app.db.session import Base
from app.orders.models import Order, OrderHistory
from app.workflow.config_models import StageReminderLog, StageSlaRule, WorkflowStageRule, WorkflowStageRuleAssignee
from app.workflow import config_service
from app.workflow.inquiry_stages import BOM_SUPPLEMENT, FINANCE_REFERENCE_PRICE, STAGES


class ConfigurableWorkflowModelTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_node_rule_and_order_history_are_persisted_without_versions(self):
        async with self.sessions() as db:
            admin = User(wecom_userid="workflow-admin", display_name="Workflow Admin", password_hash="", role="admin")
            db.add(admin)
            await db.flush()
            await config_service.ensure_stage_configs(db, admin)
            rule = await config_service.get_stage_rule(db, BOM_SUPPLEMENT)
            db.add(StageSlaRule(stage_code=BOM_SUPPLEMENT, limit_minutes=60, updated_by=admin.id))
            order = Order(order_no="CFG-001", inquiry_no="XJ-CFG-001", customer_name="Customer", current_node_id=1, current_stage_code=BOM_SUPPLEMENT, status="in_progress", created_by=admin.id)
            db.add(order)
            await db.flush()
            db.add(OrderHistory(order_id=order.id, action="create", operator_id=admin.id))
            db.add(StageReminderLog(order_id=order.id, stage_code=BOM_SUPPLEMENT, reminder_type="due", trigger_at=order.current_stage_entered_at, recipients_json="[]"))
            await db.commit()

            persisted = await db.get(Order, order.id)
            self.assertIsNone(getattr(persisted, "workflow_version_id", None))
            self.assertEqual(BOM_SUPPLEMENT, rule.stage_code)
            self.assertNotIn("workflow_config_versions", Base.metadata.tables)
            self.assertIn("workflow_stage_rules", Base.metadata.tables)
            self.assertIn("workflow_stage_rule_assignees", Base.metadata.tables)

    def test_new_migration_follows_the_current_schema(self):
        migration = Path(__file__).parents[1] / "app/db/migrations/versions/022_replace_workflow_versions_with_stage_configs.py"
        source = migration.read_text(encoding="utf-8")
        self.assertIn('down_revision = "021_seed_default_admin_password"', source)
        self.assertIn('"stage_code"', source)


class ConfigurableWorkflowServiceTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with self.sessions() as db:
            self.admin = User(wecom_userid="config-admin", display_name="Config Admin", password_hash="", role="admin")
            db.add(self.admin)
            await db.commit()
            self.admin_id = self.admin.id

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_initial_node_configs_cover_every_fixed_stage(self):
        async with self.sessions() as db:
            admin = await db.get(User, self.admin_id)
            rules = await config_service.ensure_stage_configs(db, admin)
            self.assertEqual({stage.code for stage in STAGES}, {rule.stage_code for rule in rules})

    async def test_existing_order_reads_latest_saved_node_rule(self):
        async with self.sessions() as db:
            admin = await db.get(User, self.admin_id)
            await config_service.ensure_stage_configs(db, admin)
            order = Order(order_no="CFG-SNAPSHOT-001", inquiry_no="XJ-CFG-SNAPSHOT-001", customer_name="Customer", current_node_id=1, current_stage_code=BOM_SUPPLEMENT, status="in_progress", created_by=admin.id)
            db.add(order)
            await db.flush()
            rule = await config_service.get_stage_rule(db, BOM_SUPPLEMENT)
            rule.complete_targets = {FINANCE_REFERENCE_PRICE}
            await config_service.update_stage_rule(db, rule)
            runtime_rule = await config_service.get_order_stage_rule(db, order)
            self.assertEqual({FINANCE_REFERENCE_PRICE}, runtime_rule.complete_targets)


if __name__ == "__main__":
    unittest.main()
