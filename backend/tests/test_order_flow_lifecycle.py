"""Tests for continuous flow actions that replace new-order approvals."""
import os
import unittest

os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.auth.models import User
from app.db.session import Base
from app.orders import service
from app.orders.models import Order
from app.workflow.inquiry_stages import BOM_SUPPLEMENT, INQUIRY_START
from app.workflow.level_models import OrderStageAssignee


class OrderFlowLifecycleTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def _seed(self):
        async with self.sessions() as db:
            creator = User(wecom_userid="creator", display_name="Creator", password_hash="", role="approver")
            admin = User(wecom_userid="admin", display_name="Admin", password_hash="", role="admin")
            db.add_all([creator, admin])
            await db.flush()
            order = Order(
                order_no="FLOW-001", inquiry_no="XJ-FLOW-001", customer_name="Customer",
                current_node_id=1, current_stage_code=INQUIRY_START,
                status="in_progress", created_by=creator.id,
            )
            db.add(order)
            db.add(OrderStageAssignee(stage_code=INQUIRY_START, user_id=creator.id))
            await db.commit()
            return order.id, creator.id, admin.id

    async def test_handler_completes_current_stage_into_the_next_confirmed_stage(self):
        order_id, creator_id, _ = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            creator = await db.get(User, creator_id)
            updated = await service.complete_inquiry_stage(db, order, creator)
            self.assertEqual(BOM_SUPPLEMENT, updated.current_stage_code)
            self.assertEqual("in_progress", updated.status)

    async def test_paused_order_cannot_flow_and_creator_can_resume_it(self):
        order_id, creator_id, _ = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            creator = await db.get(User, creator_id)
            await service.change_order_lifecycle(db, order, creator, "pause")
            self.assertEqual("paused", order.status)
            with self.assertRaisesRegex(ValueError, "暂停"):
                await service.complete_inquiry_stage(db, order, creator)
            await service.change_order_lifecycle(db, order, creator, "resume")
            self.assertEqual("in_progress", order.status)

    async def test_only_an_admin_can_restore_a_terminated_order(self):
        order_id, creator_id, admin_id = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            creator = await db.get(User, creator_id)
            admin = await db.get(User, admin_id)
            await service.change_order_lifecycle(db, order, creator, "terminate")
            with self.assertRaisesRegex(PermissionError, "管理员"):
                await service.change_order_lifecycle(db, order, creator, "restore")
            await service.change_order_lifecycle(db, order, admin, "restore")
            self.assertEqual("in_progress", order.status)
