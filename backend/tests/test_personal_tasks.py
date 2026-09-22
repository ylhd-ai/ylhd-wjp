import os
import unittest
from datetime import datetime, timedelta

os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"
os.environ["DEBUG"] = "false"

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy import select

from app.auth.models import User
from app.db.session import Base
from app.orders.models import Order
from app.personal_tasks import service
from app.workflow import config_service
from app.workflow.config_models import StageSlaRule, WorkflowStageRuleAssignee
from app.workflow.inquiry_stages import PROJECT_FORM_SUPPLEMENT


class PersonalTasksTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with self.sessions() as db:
            self.admin = User(
                wecom_userid="personal-admin",
                display_name="Admin",
                password_hash="",
                role="admin",
            )
            self.owner = User(
                wecom_userid="personal-owner",
                display_name="Owner",
                password_hash="",
                role="viewer",
            )
            self.other = User(
                wecom_userid="personal-other",
                display_name="Other",
                password_hash="",
                role="viewer",
            )
            db.add_all([self.admin, self.owner, self.other])
            await db.flush()
            await config_service.ensure_stage_configs(db, self.admin)
            rule = await config_service.get_stage_rule(db, PROJECT_FORM_SUPPLEMENT)
            rule.assignee_user_ids = {self.owner.id}
            await config_service.update_stage_rule(db, rule)
            db.add(StageSlaRule(stage_code=PROJECT_FORM_SUPPLEMENT, limit_minutes=60, updated_by=self.admin.id))
            db.add(Order(
                order_no="TASK-001",
                inquiry_no="XJ-TASK-001",
                project_no="PRJ-TASK-001",
                customer_name="Demo Customer",
                current_node_id=2,
                current_stage_code=PROJECT_FORM_SUPPLEMENT,
                status="in_progress",
                created_by=self.owner.id,
            ))
            await db.commit()

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_lists_system_and_manual_tasks_with_personal_summary(self):
        async with self.sessions() as db:
            manual = await service.create_manual_task(
                db,
                self.owner,
                title="跟进客户报价",
                note="补充报价依据",
                due_at=datetime.now() + timedelta(days=1),
                priority="high",
            )
            await db.commit()
            result = await service.list_personal_tasks(db, self.owner)

        self.assertEqual({"system", "manual"}, {item["task_type"] for item in result["items"]})
        self.assertEqual(2, result["summary"]["total"])
        self.assertEqual(2, result["summary"]["pending"])
        self.assertEqual(manual.id, next(item["id"] for item in result["items"] if item["task_type"] == "manual"))
        system = next(item for item in result["items"] if item["task_type"] == "system")
        self.assertFalse(system["can_delete"])
        self.assertFalse(system["can_complete"])
        self.assertEqual("XJ-TASK-001", system["inquiry_no"])
        self.assertEqual("PRJ-TASK-001", system["project_no"])
        self.assertIsNotNone(system["due_at"])

    async def test_manual_task_can_be_completed_and_summary_updates(self):
        async with self.sessions() as db:
            task = await service.create_manual_task(db, self.owner, title="准备会议")
            await db.commit()
            await service.complete_manual_task(db, self.owner, task.id)
            await db.commit()
            result = await service.list_personal_tasks(db, self.owner)

        manual = next(item for item in result["items"] if item["task_type"] == "manual")
        self.assertEqual("completed", manual["status"])
        self.assertEqual(1, result["summary"]["pending"])
        self.assertEqual(1, result["summary"]["completed"])

    async def test_manual_task_is_isolated_to_its_owner(self):
        async with self.sessions() as db:
            task = await service.create_manual_task(db, self.owner, title="仅本人可见")
            await db.commit()
            with self.assertRaises(LookupError):
                await service.update_manual_task(db, self.other, task.id, title="越权修改")
            with self.assertRaises(LookupError):
                await service.delete_manual_task(db, self.other, task.id)
            other_result = await service.list_personal_tasks(db, self.other)

        self.assertEqual([], other_result["items"])
