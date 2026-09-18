"""Tests for triggered ERP binding and idempotent workflow transitions."""
import os
import unittest
from dataclasses import replace

os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.auth.models import User
from app.db.session import Base
from app.erp.contracts import PlanOrderRecord, SalesOrderCandidate
from app.erp.models import ErpOrderBinding, ErpOrderSnapshot
from app.erp import service
from app.orders.models import Order, OrderHistory
from app.workflow.inquiry_stages import ERP_ORDER_REVIEWED, ERP_ORDER_SUBMITTED, PLAN_ORDER_APPROVED, PMC_CALCULATION_COMPLETE


def candidate(document_status: str = "C") -> SalesOrderCandidate:
    return SalesOrderCandidate(
        fid="100", entry_id="1001", bill_no="SO-100", business_unit="BU", salesperson="Sales",
        order_date="2026-09-18", customer_code="C-1", customer_name=None, customer_grade="A",
        project_no="P-1", specification="Spec", product_name="Product", product_type=None,
        material_code="MAT-1", quantity="10", shipped_quantity="0", remaining_quantity="10",
        delivery_date="2026-10-01", mrp_status="0", document_status=document_status,
    )


class FakeGateway:
    def __init__(self, sales: SalesOrderCandidate, plans: list[PlanOrderRecord]) -> None:
        self.sales = sales
        self.plans = plans

    async def get_sales_order(self, fid: str, entry_id: str) -> SalesOrderCandidate | None:
        return self.sales if (fid, entry_id) == (self.sales.fid, self.sales.entry_id) else None

    async def find_plan_orders(self, sales_entry_id: str, project_no: str, material_code: str) -> list[PlanOrderRecord]:
        return self.plans


class ErpOrderServiceTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()

    async def _seed(self) -> tuple[int, int]:
        async with self.sessions() as db:
            actor = User(wecom_userid="handler", display_name="Handler", password_hash="", role="approver")
            db.add(actor)
            await db.flush()
            order = Order(order_no="ERP-SVC-1", customer_name="Customer", project_no="P-1", created_by=actor.id,
                          current_node_id=3, current_stage_code=ERP_ORDER_SUBMITTED, status="in_progress")
            db.add(order)
            await db.commit()
            return order.id, actor.id

    async def test_binding_persists_selected_sales_entry_and_moves_to_reviewed(self) -> None:
        order_id, actor_id = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            actor = await db.get(User, actor_id)
            binding = await service.bind_sales_order(db, order, actor, "100", "1001", gateway=FakeGateway(candidate(), []))

            self.assertEqual("100", binding.sales_order_fid)
            self.assertEqual(ERP_ORDER_REVIEWED, order.current_stage_code)
            self.assertIsNotNone((await db.execute(select(ErpOrderSnapshot))).scalar_one_or_none())

    async def test_audited_order_then_direct_mrp_plan_advances_once_each(self) -> None:
        order_id, actor_id = await self._seed()
        plan = PlanOrderRecord(fid="201", bill_no="PLN-201", sales_entry_id="1001", sales_order_no="SO-100",
            project_no="P-1", material_code="MAT-1", quantity="10", data_source="1", document_status="C",
            association_method="sales_entry", association_verified=True)
        gateway = FakeGateway(candidate("C"), [plan])
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            actor = await db.get(User, actor_id)
            await service.bind_sales_order(db, order, actor, "100", "1001", gateway=gateway)
            await service.refresh_triggered_status(db, order_id, trigger="binding", gateway=gateway)
            self.assertEqual(PMC_CALCULATION_COMPLETE, order.current_stage_code)
            await service.refresh_triggered_status(db, order_id, trigger="manual", gateway=gateway)
            self.assertEqual(PLAN_ORDER_APPROVED, order.current_stage_code)
            await service.refresh_triggered_status(db, order_id, trigger="manual", gateway=gateway)
            history = (await db.execute(select(OrderHistory).where(OrderHistory.order_id == order_id, OrderHistory.action == "erp_sync_transition"))).scalars().all()
            self.assertEqual(2, len(history))