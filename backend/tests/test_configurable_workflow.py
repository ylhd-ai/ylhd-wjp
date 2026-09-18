"""Tests for versioned workflow configuration persistence."""
import os
import unittest
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.auth.models import User
from app.db.session import Base
from app.orders.models import Order, OrderHistory
from app.workflow.config_models import (
    StageReminderLog,
    StageSlaRule,
    WorkflowConfigVersion,
    WorkflowStageRule,
    WorkflowStageRuleAssignee,
)
from app.workflow import config_service
from app.workflow.inquiry_stages import STAGES


class ConfigurableWorkflowModelTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_versioned_rule_models_and_order_snapshot_fields_are_persisted(self):
        async with self.sessions() as db:
            admin = User(
                wecom_userid="workflow-admin",
                display_name="Workflow Admin",
                password_hash="",
                role="admin",
            )
            db.add(admin)
            await db.flush()
            version = WorkflowConfigVersion(version_no=1, status="published", created_by=admin.id)
            db.add(version)
            await db.flush()
            rule = WorkflowStageRule(
                workflow_version_id=version.id,
                stage_code="inquiry_start",
                completion_modes="manual",
                file_policy="edit",
            )
            db.add(rule)
            await db.flush()
            db.add(WorkflowStageRuleAssignee(stage_rule_id=rule.id, user_id=admin.id))
            db.add(
                StageSlaRule(
                    stage_code="inquiry_start",
                    limit_minutes=60,
                    updated_by=admin.id,
                )
            )
            order = Order(
                order_no="CFG-001",
                inquiry_no="XJ-CFG-001",
                customer_name="Customer",
                current_node_id=1,
                current_stage_code="inquiry_start",
                status="in_progress",
                created_by=admin.id,
                workflow_version_id=version.id,
            )
            db.add(order)
            await db.flush()
            db.add(
                OrderHistory(
                    order_id=order.id,
                    action="create",
                    operator_id=admin.id,
                    workflow_version_id=version.id,
                )
            )
            db.add(
                StageReminderLog(
                    order_id=order.id,
                    stage_code="inquiry_start",
                    reminder_type="due",
                    trigger_at=order.current_stage_entered_at,
                    recipients_json="[]",
                )
            )
            await db.commit()

            persisted = await db.get(Order, order.id)
            self.assertEqual(version.id, persisted.workflow_version_id)
            self.assertIsNotNone(persisted.current_stage_entered_at)
            self.assertIn("workflow_config_versions", Base.metadata.tables)
            self.assertIn("workflow_stage_rules", Base.metadata.tables)
            self.assertIn("workflow_stage_rule_assignees", Base.metadata.tables)
            self.assertIn("stage_sla_rules", Base.metadata.tables)
            self.assertIn("stage_reminder_logs", Base.metadata.tables)

    def test_migration_uses_batch_operations_for_sqlite_order_schema_changes(self):
        migration = Path(__file__).parents[1] / "app/db/migrations/versions/015_add_configurable_workflow.py"
        source = migration.read_text(encoding="utf-8")
        self.assertIn('dialect.name == "sqlite"', source)
        self.assertIn('batch_alter_table("orders"', source)
        self.assertIn('batch_alter_table("order_history"', source)


class ConfigurableWorkflowServiceTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with self.sessions() as db:
            self.admin = User(
                wecom_userid="config-admin",
                display_name="Config Admin",
                password_hash="",
                role="admin",
            )
            db.add(self.admin)
            await db.commit()
            self.admin_id = self.admin.id

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_initial_version_and_first_draft_cover_every_fixed_stage(self):
        async with self.sessions() as db:
            admin = await db.get(User, self.admin_id)
            published = await config_service.ensure_initial_published_version(db, admin)
            draft = await config_service.get_or_create_draft(db, admin)
            self.assertEqual("published", published.status)
            self.assertEqual("draft", draft.status)
            self.assertEqual(
                {stage.code for stage in STAGES},
                {rule.stage_code for rule in await config_service.list_version_rules(db, draft.id)},
            )

    async def test_publish_rejects_self_target_and_old_order_keeps_its_version(self):
        async with self.sessions() as db:
            admin = await db.get(User, self.admin_id)
            v1 = await config_service.ensure_initial_published_version(db, admin)
            order = Order(
                order_no="CFG-SNAPSHOT-001",
                inquiry_no="XJ-CFG-SNAPSHOT-001",
                customer_name="Customer",
                current_node_id=1,
                current_stage_code="inquiry_start",
                status="in_progress",
                created_by=admin.id,
                workflow_version_id=v1.id,
            )
            db.add(order)
            await db.flush()
            draft = await config_service.get_or_create_draft(db, admin)
            rules = await config_service.list_version_rule_inputs(db, draft.id)
            invalid = [config_service.StageRuleInput(**rule.__dict__) for rule in rules]
            invalid[0].complete_targets = {"inquiry_start"}
            await config_service.replace_draft_rules(db, draft, invalid)
            with self.assertRaisesRegex(ValueError, "自身"):
                await config_service.publish_draft(db, draft, admin)

            valid = [config_service.StageRuleInput(**rule.__dict__) for rule in rules]
            valid[0].completion_modes = {"manual", "auto"}
            await config_service.replace_draft_rules(db, draft, valid)
            v2 = await config_service.publish_draft(db, draft, admin)
            runtime_rule = await config_service.get_order_stage_rule(db, order)
            self.assertEqual(v1.id, runtime_rule.workflow_version_id)
            self.assertNotEqual(v2.id, runtime_rule.workflow_version_id)
