"""Tests for triggered ERP binding and idempotent workflow transitions."""
import os
import unittest
from dataclasses import replace

os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.auth.models import User
from app.dashboard import models as _dashboard_models
from app.developer.models import ErpRuntimeConfig
from app.db.session import Base
from app.erp.contracts import PlanOrderRecord, SalesOrderCandidate
from app.erp.models import ErpOrderBinding, ErpOrderSnapshot, ErpSyncRun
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

    async def find_supply_documents(self, plans: list[PlanOrderRecord]) -> list:
        return []


class FailingStatusGateway(FakeGateway):
    async def get_sales_order(self, fid: str, entry_id: str) -> SalesOrderCandidate | None:
        raise RuntimeError("plan-order field FQty is missing")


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

    async def test_binding_immediately_syncs_the_entered_erp_stage(self) -> None:
        from app.erp import routes as erp_routes
        from app.erp.schemas import ErpBindRequest

        order_id, actor_id = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            actor = await db.get(User, actor_id)
            actor.role = "admin"

            result = await erp_routes.bind_erp_sales_order(
                order_id,
                ErpBindRequest(sales_order_fid="100", sales_order_entry_id="1001"),
                db,
                actor,
                FakeGateway(candidate("C"), []),
            )

            self.assertEqual("waiting", result.status)
            self.assertEqual(PMC_CALCULATION_COMPLETE, order.current_stage_code)
            self.assertEqual(2, len((await db.execute(select(ErpSyncRun))).scalars().all()))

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
    async def test_erp_transition_resets_next_stage_sync_window(self) -> None:
        from datetime import datetime

        order_id, actor_id = await self._seed()
        gateway = FakeGateway(candidate("C"), [])
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            actor = await db.get(User, actor_id)
            binding = await service.bind_sales_order(db, order, actor, "100", "1001", gateway=gateway)
            binding.last_status_sync_at = datetime(2026, 9, 21, 7, 0, 0)
            order.current_stage_entered_at = datetime(2026, 9, 21, 6, 59, 0)

            await service.refresh_triggered_status(db, order_id, trigger="periodic", gateway=gateway)

            self.assertEqual(PMC_CALCULATION_COMPLETE, order.current_stage_code)
            self.assertIsNone(binding.last_status_sync_at)

    async def test_scheduler_keeps_next_stage_refresh_immediate(self) -> None:
        from datetime import datetime
        from app.erp.sync_scheduler import run_sync_cycle

        order_id, actor_id = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            order.current_stage_code = ERP_ORDER_REVIEWED
            binding = ErpOrderBinding(
                order_id=order.id, sales_order_fid="100", sales_order_entry_id="1001",
                sales_order_no="SO-100", bound_by=actor_id,
            )
            db.add(binding)
            db.add(ErpRuntimeConfig(
                id=1, erp_enabled=True, status_sync_interval_minutes=2,
                material_sync_interval_minutes=15, material_sync_scan_seconds=30,
            ))
            await db.commit()

            processed = await run_sync_cycle(
                db, FakeGateway(candidate("C"), []), None, datetime(2026, 9, 21, 7, 0, 0)
            )

            self.assertEqual(1, processed)
            self.assertEqual(PMC_CALCULATION_COMPLETE, order.current_stage_code)
            self.assertIsNotNone(binding.last_status_sync_at)
            runs = (await db.execute(select(ErpSyncRun).order_by(ErpSyncRun.id))).scalars().all()
            self.assertEqual(["status", "status"], [run.sync_kind for run in runs])
            self.assertTrue(all(run.status == "success" for run in runs))

    async def test_entry_sync_handles_consecutive_erp_stages_in_one_request(self) -> None:
        order_id, actor_id = await self._seed()
        plan = PlanOrderRecord(
            fid="201", bill_no="PLN-201", sales_entry_id="1001", sales_order_no="SO-100",
            project_no="P-1", material_code="MAT-1", quantity="10", data_source="1",
            document_status="C", association_method="sales_entry", association_verified=True,
        )
        gateway = FakeGateway(candidate("C"), [plan])
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            actor = await db.get(User, actor_id)
            await service.bind_sales_order(db, order, actor, "100", "1001", gateway=gateway)

            result = await service.refresh_current_erp_stage(
                db, order_id, gateway=gateway, trigger="entry",
            )

            self.assertEqual("advanced", result["status"])
            self.assertEqual(PLAN_ORDER_APPROVED, order.current_stage_code)
            runs = (await db.execute(select(ErpSyncRun).order_by(ErpSyncRun.id))).scalars().all()
            self.assertEqual(["status", "status"], [run.sync_kind for run in runs])
            self.assertTrue(all(run.status == "success" for run in runs))

    async def test_entry_sync_returns_syncing_when_order_lock_is_held(self) -> None:
        from datetime import UTC, datetime, timedelta

        order_id, actor_id = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            actor = await db.get(User, actor_id)
            binding = await service.bind_sales_order(
                db, order, actor, "100", "1001", gateway=FakeGateway(candidate(), []),
            )
            binding.sync_lock_until = datetime.now(UTC).replace(tzinfo=None) + timedelta(minutes=1)

            result = await service.refresh_current_erp_stage(
                db, order_id, gateway=FakeGateway(candidate(), []), trigger="entry",
            )

            self.assertEqual("syncing", result["status"])
            self.assertEqual([], (await db.execute(select(ErpSyncRun))).scalars().all())

    async def test_flow_entry_into_material_erp_stage_immediately_syncs(self) -> None:
        from app.orders import routes as order_routes
        from app.workflow.inquiry_stages import SUPPLY_ORDERS_RELEASED

        order_id, actor_id = await self._seed()
        plan = PlanOrderRecord(
            fid="201", bill_no="PLN-201", sales_entry_id="1001", sales_order_no="SO-100",
            project_no="P-1", material_code="MAT-1", quantity="10", data_source="1",
            document_status="C", association_method="sales_entry", association_verified=True,
        )
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            actor = await db.get(User, actor_id)
            await service.bind_sales_order(
                db, order, actor, "100", "1001", gateway=FakeGateway(candidate(), [plan]),
            )
            order.current_stage_code = SUPPLY_ORDERS_RELEASED

            result = await order_routes.sync_entered_erp_stage(
                db, order, gateway=FakeGateway(candidate(), [plan]),
            )

            self.assertEqual("waiting", result["status"])
            run = (await db.execute(select(ErpSyncRun).order_by(ErpSyncRun.id.desc()))).scalar_one()
            self.assertEqual("material", run.sync_kind)
            self.assertEqual("success", run.status)

    async def test_manual_refresh_respects_an_existing_order_sync_lock(self) -> None:
        from datetime import UTC, datetime, timedelta
        from app.erp import routes as erp_routes

        order_id, actor_id = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            actor = await db.get(User, actor_id)
            actor.role = "admin"
            binding = await service.bind_sales_order(
                db, order, actor, "100", "1001", gateway=FakeGateway(candidate(), []),
            )
            binding.sync_lock_until = datetime.now(UTC).replace(tzinfo=None) + timedelta(minutes=1)

            result = await erp_routes.refresh_erp_sync(
                order_id, db, actor, FakeGateway(candidate(), []),
            )

            self.assertEqual("syncing", result.status)
            self.assertEqual([], (await db.execute(select(ErpSyncRun))).scalars().all())
    async def test_scheduler_records_status_sync_failure_for_ui(self) -> None:
        from datetime import datetime
        from app.erp.sync_scheduler import run_sync_cycle

        order_id, actor_id = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            order.current_stage_code = PMC_CALCULATION_COMPLETE
            db.add(ErpOrderBinding(
                order_id=order.id, sales_order_fid="100", sales_order_entry_id="1001",
                sales_order_no="SO-100", bound_by=actor_id,
            ))
            db.add(ErpRuntimeConfig(
                id=1, erp_enabled=True, status_sync_interval_minutes=2,
                material_sync_interval_minutes=15, material_sync_scan_seconds=30,
            ))
            await db.commit()

            processed = await run_sync_cycle(
                db, FailingStatusGateway(candidate("C"), []), None,
                datetime(2026, 9, 21, 7, 0, 0),
            )

            run = (await db.execute(select(ErpSyncRun))).scalar_one()
            self.assertEqual(1, processed)
            self.assertEqual("status", run.sync_kind)
            self.assertEqual("failed", run.status)
            self.assertIn("FQty", run.error_message)

    async def test_erp_detail_hides_old_status_failure_after_entering_manual_stage(self) -> None:
        from app.erp.routes import get_erp_detail

        order_id, actor_id = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            actor = await db.get(User, actor_id)
            order.current_stage_code = PLAN_ORDER_APPROVED
            binding = ErpOrderBinding(
                order_id=order.id, sales_order_fid="100", sales_order_entry_id="1001",
                sales_order_no="SO-100", bound_by=actor_id,
            )
            db.add(binding)
            await db.flush()
            db.add(ErpSyncRun(
                binding_id=binding.id, order_id=order.id, trigger="periodic",
                sync_kind="status", status="failed", error_message="session expired",
            ))
            await db.flush()

            detail = await get_erp_detail(order_id, db, actor)

            self.assertIsNone(detail.last_error)

            order.current_stage_code = PMC_CALCULATION_COMPLETE
            current_stage_detail = await get_erp_detail(order_id, db, actor)

            self.assertEqual(current_stage_detail.last_error, "ERP 正在重新连接，系统将自动重试")
