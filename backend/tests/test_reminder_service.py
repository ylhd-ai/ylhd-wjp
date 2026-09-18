"""Tests for configurable stage SLA reminders."""
import os
import unittest
from datetime import datetime, timedelta

os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"

from app.config import Settings

# Isolated model tests must not load deployment-only .env entries.
Settings.model_config["env_file"] = None
Settings.model_config["extra"] = "ignore"

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.auth.models import User
from app.db.session import Base
from app.orders.models import NotificationOutbox, Order
from app.workflow import reminder_service
from app.workflow.config_models import (
    StageReminderLog,
    StageSlaRule,
    WorkflowConfigVersion,
    WorkflowStageRule,
    WorkflowStageRuleAssignee,
)


class StageSlaReminderServiceTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        self.now = datetime(2026, 9, 18, 10, 0, 0)
        async with self.sessions() as db:
            self.admin = User(
                wecom_userid="admin-reminder",
                display_name="Admin",
                password_hash="",
                role="admin",
            )
            self.assignee = User(
                wecom_userid="pmc-reminder",
                display_name="PMC",
                password_hash="",
                role="approver",
            )
            db.add_all([self.admin, self.assignee])
            await db.flush()

            version = WorkflowConfigVersion(
                version_no=1,
                status="published",
                created_by=self.admin.id,
                published_by=self.admin.id,
            )
            db.add(version)
            await db.flush()
            rule = WorkflowStageRule(
                workflow_version_id=version.id,
                stage_code="inquiry_start",
                completion_modes="manual",
            )
            db.add(rule)
            await db.flush()
            db.add(WorkflowStageRuleAssignee(stage_rule_id=rule.id, user_id=self.assignee.id))
            self.order = Order(
                order_no="REM-001",
                inquiry_no="XJ-REM-001",
                customer_name="Reminder Customer",
                current_node_id=1,
                current_stage_code="inquiry_start",
                current_stage_entered_at=self.now - timedelta(minutes=61),
                workflow_version_id=version.id,
                status="in_progress",
                created_by=self.admin.id,
            )
            db.add(self.order)
            db.add(
                StageSlaRule(
                    stage_code="inquiry_start",
                    limit_minutes=120,
                    recipient_types_json='["assignee", "creator", "admin"]',
                    updated_by=self.admin.id,
                )
            )
            await db.commit()
            self.order_id = self.order.id

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_rule_change_immediately_affects_open_order_and_only_queues_outbox(self):
        async with self.sessions() as db:
            self.assertEqual([], await reminder_service.scan_stage_sla_reminders(db, now=self.now))

            sla = await db.get(StageSlaRule, "inquiry_start")
            sla.limit_minutes = 60
            await db.flush()
            created = await reminder_service.scan_stage_sla_reminders(db, now=self.now)
            await db.commit()

            self.assertEqual(1, len(created))
            self.assertEqual("overdue", created[0].reminder_type)
            self.assertEqual(self.now - timedelta(minutes=1), created[0].trigger_at)
            outbox_rows = (await db.execute(select(NotificationOutbox))).scalars().all()
            self.assertEqual(1, len(outbox_rows))
            self.assertEqual("pending", outbox_rows[0].status)
            self.assertEqual({"admin-reminder", "pmc-reminder"}, set(outbox_rows[0].touser.split("|")))

    async def test_same_order_stage_type_and_trigger_time_is_not_queued_twice(self):
        async with self.sessions() as db:
            sla = await db.get(StageSlaRule, "inquiry_start")
            sla.limit_minutes = 60
            await db.flush()

            first = await reminder_service.scan_stage_sla_reminders(db, now=self.now)
            second = await reminder_service.scan_stage_sla_reminders(db, now=self.now)
            await db.commit()

            self.assertEqual(1, len(first))
            self.assertEqual([], second)
            logs = (await db.execute(select(StageReminderLog))).scalars().all()
            outbox_rows = (await db.execute(select(NotificationOutbox))).scalars().all()
            self.assertEqual(1, len(logs))
            self.assertEqual(1, len(outbox_rows))

    async def test_completed_order_is_not_reminded(self):
        async with self.sessions() as db:
            order = await db.get(Order, self.order_id)
            order.status = "completed"
            sla = await db.get(StageSlaRule, "inquiry_start")
            sla.limit_minutes = 60
            await db.flush()

            created = await reminder_service.scan_stage_sla_reminders(db, now=self.now)
            self.assertEqual([], created)
            self.assertEqual([], (await db.execute(select(NotificationOutbox))).scalars().all())
