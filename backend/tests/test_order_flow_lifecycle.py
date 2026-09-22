"""Tests for continuous flow actions that replace new-order approvals."""
import os
import unittest

os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy import select

from app.auth.models import User
from app.db.session import Base
from app.orders import service
from app.orders.models import Order, OrderHistory
from app.workflow.config_models import WorkflowStageRule
from app.workflow import config_service
from app.workflow.inquiry_stages import BOM_SUPPLEMENT, FINANCE_REFERENCE_PRICE, INQUIRY_START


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
            await config_service.ensure_stage_configs(db, admin)
            current_rule = await config_service.get_stage_rule(db, INQUIRY_START)
            current_rule.complete_targets = {FINANCE_REFERENCE_PRICE}
            current_rule.assignee_user_ids = {creator.id}
            await config_service.update_stage_rule(db, current_rule)
            order = Order(
                order_no="FLOW-001", inquiry_no="XJ-FLOW-001", customer_name="Customer",
                current_node_id=1, current_stage_code=INQUIRY_START,
                status="in_progress", created_by=creator.id,
            )
            db.add(order)
            await db.commit()
            return order.id, creator.id, admin.id

    async def test_handler_completes_current_stage_into_the_next_confirmed_stage(self):
        order_id, creator_id, _ = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            creator = await db.get(User, creator_id)
            updated = await service.complete_inquiry_stage(
                db, order, creator, target_stage_code=FINANCE_REFERENCE_PRICE
            )
            self.assertEqual(FINANCE_REFERENCE_PRICE, updated.current_stage_code)
            self.assertEqual("in_progress", updated.status)
            self.assertIsNotNone(updated.current_stage_entered_at)
            history = (await db.execute(select(OrderHistory).where(OrderHistory.order_id == order.id))).scalars().all()

    async def test_rejection_uses_the_bound_version_target_and_records_reason(self):
        order_id, creator_id, _ = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            creator = await db.get(User, creator_id)
            rule = (await db.execute(
                select(WorkflowStageRule).where(
                    WorkflowStageRule.stage_code == INQUIRY_START,
                )
            )).scalar_one()
            rule.reject_targets_json = f'["{BOM_SUPPLEMENT}"]'
            updated = await service.reject_inquiry_stage(
                db, order, creator, "资料缺少报价依据", target_stage_code=BOM_SUPPLEMENT
            )
            self.assertEqual(BOM_SUPPLEMENT, updated.current_stage_code)
            history = (await db.execute(select(OrderHistory).where(OrderHistory.order_id == order.id))).scalars().all()
            self.assertEqual(history[-1].comment, "资料缺少报价依据")

    async def test_erp_rule_cannot_be_completed_manually_even_when_user_is_assigned(self):
        order_id, creator_id, _ = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            creator = await db.get(User, creator_id)
            rule = (await db.execute(
                select(WorkflowStageRule).where(
                    WorkflowStageRule.stage_code == INQUIRY_START,
                )
            )).scalar_one()
            rule.completion_modes = '["erp"]'
            self.assertFalse(await service.can_handle_current_inquiry_stage(db, order, creator))
            with self.assertRaisesRegex(ValueError, "人工"):
                await service.complete_inquiry_stage(db, order, creator, target_stage_code=FINANCE_REFERENCE_PRICE)

    async def test_special_transition_uses_only_the_versioned_special_target(self):
        order_id, creator_id, _ = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            creator = await db.get(User, creator_id)
            rule = (await db.execute(
                select(WorkflowStageRule).where(
                    WorkflowStageRule.stage_code == INQUIRY_START,
                )
            )).scalar_one()
            rule.special_targets_json = '{"无需运算": ["bom_supplement"]}'
            updated = await service.complete_inquiry_stage(
                db,
                order,
                creator,
                target_stage_code=BOM_SUPPLEMENT,
                transition_key="无需运算",
            )
            self.assertEqual(BOM_SUPPLEMENT, updated.current_stage_code)
            self.assertEqual("stage_无需运算", (await db.execute(
                select(OrderHistory.action).where(OrderHistory.order_id == order.id).order_by(OrderHistory.id.desc())
            )).scalar_one())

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

    async def test_creator_can_update_basic_info_without_flow_changes_or_history(self):
        order_id, creator_id, _ = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            creator = await db.get(User, creator_id)
            original = (order.current_stage_code, order.current_node_id, order.status, order.version)

            updated = await service.update_order_basic_info(
                db, order, creator, "  New Customer  ", "  A Customer ", 12.5
            )

            self.assertEqual("New Customer", updated.customer_name)
            self.assertEqual("A Customer", updated.customer_level)
            self.assertEqual(12.5, updated.quantity)
            self.assertEqual(original, (updated.current_stage_code, updated.current_node_id, updated.status, updated.version))
            history = (await db.execute(select(OrderHistory).where(OrderHistory.order_id == order.id))).scalars().all()
            self.assertEqual([], history)

    async def test_admin_can_update_basic_info_on_terminated_order(self):
        order_id, _, admin_id = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            admin = await db.get(User, admin_id)
            order.status = "terminated"
            original_version = order.version

            updated = await service.update_order_basic_info(
                db, order, admin, "Admin Updated", None, None
            )

            self.assertEqual("Admin Updated", updated.customer_name)
            self.assertIsNone(updated.customer_level)
            self.assertIsNone(updated.quantity)
            self.assertEqual("terminated", updated.status)
            self.assertEqual(original_version, updated.version)

    async def test_non_creator_non_admin_cannot_update_basic_info(self):
        order_id, _, _ = await self._seed()
        async with self.sessions() as db:
            outsider = User(wecom_userid="outsider", display_name="Outsider", password_hash="", role="approver")
            db.add(outsider)
            await db.flush()
            order = await db.get(Order, order_id)

            with self.assertRaises(PermissionError):
                await service.update_order_basic_info(db, order, outsider, "Should Not Update", None, 1)

    async def test_basic_info_rejects_blank_customer_and_negative_quantity(self):
        order_id, creator_id, _ = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            creator = await db.get(User, creator_id)

            with self.assertRaises(ValueError):
                await service.update_order_basic_info(db, order, creator, "  ", None, 1)
            with self.assertRaises(ValueError):
                await service.update_order_basic_info(db, order, creator, "Customer", None, -1)
