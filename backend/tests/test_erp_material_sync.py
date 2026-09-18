"""Tests for ERP material synchronization and binding guards."""
import json
import os
import unittest
from datetime import UTC, datetime, timedelta
from decimal import Decimal

os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"
os.environ["DEBUG"] = "false"

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy import select

from app.auth.models import User
from app.db.session import Base
from app.erp import service as erp_service
from app.erp.contracts import PlanOrderRecord, SupplyDocumentRecord
from app.erp.models import ErpOrderBinding, ErpOrderSnapshot, ErpSupplyDocumentSnapshot, ErpSyncRun
from app.orders import service as order_service
from app.orders.models import Order, OrderHistory
from app.workflow.config_models import (
    WorkflowConfigVersion, WorkflowStageRule, WorkflowStageRuleAssignee,
)
from app.workflow.inquiry_stages import STAGES, get_previous_material_stage


class FakeGateway:
    def __init__(self, plans=None, documents=None, error: Exception | None = None):
        self.plans = plans or []
        self.documents = documents or []
        self.error = error
        self.material_calls = 0

    async def find_plan_orders(self, sales_entry_id, project_no, material_code):
        return self.plans

    async def find_supply_documents(self, plan_orders):
        self.material_calls += 1
        if self.error is not None:
            raise self.error
        return self.documents


def _supply(document_type, fid, bill_no, material, requested=None, quantity=None, received=None):
    return SupplyDocumentRecord(
        document_type=document_type,
        fid=fid,
        bill_no=bill_no,
        created_at="2026-09-01",
        document_status="C",
        creator="采购员",
        creator_field_verified=True,
        material_code=material,
        material_name=f"物料{material}",
        project_no="LX-202608-001",
        requested_quantity=requested,
        quantity=quantity,
        received_quantity=received,
        expected_date="2026-10-15",
        association_method="project_material_fallback",
    )


class ErpMaterialSyncTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with self.sessions() as db:
            admin = User(wecom_userid="erp-admin", display_name="ERP Admin", password_hash="", role="admin")
            db.add(admin)
            await db.flush()
            version = WorkflowConfigVersion(version_no=1, status="published", created_by=admin.id, published_by=admin.id)
            db.add(version)
            await db.flush()
            for stage in STAGES:
                previous = get_previous_material_stage(stage.code)
                reject_target = previous.code if previous is not None else stage.code
                db.add(WorkflowStageRule(
                    workflow_version_id=version.id,
                    stage_code=stage.code,
                    completion_modes='["manual"]',
                    file_policy="none",
                    requires_project_no=stage.project_no_required,
                    complete_targets_json=json.dumps([stage.next_code] if stage.next_code else []),
                    reject_targets_json=json.dumps([reject_target]),
                ))
            order = Order(
                order_no="ERP-SYNC-001",
                inquiry_no="XJ-ERP-001",
                customer_name="客户",
                current_node_id=3,
                current_stage_code="supply_orders_released",
                status="in_progress",
                created_by=admin.id,
                project_no="LX-202608-001",
            )
            db.add(order)
            await db.flush()
            binding = ErpOrderBinding(
                order_id=order.id,
                sales_order_fid="101",
                sales_order_entry_id="1001",
                sales_order_no="XSDD-001",
                bound_by=admin.id,
            )
            db.add(binding)
            await db.flush()
            db.add(ErpOrderSnapshot(
                binding_id=binding.id,
                order_id=order.id,
                document_status_code="C",
                mrp_status_code="1",
                payload_json=json.dumps({
                    "material_code": "M-001",
                    "project_no": "LX-202608-001",
                    "document_status": "C",
                    "customer_name": "客户",
                    "quantity": "500",
                    "delivery_date": "2026-10-15",
                }),
            ))
            await db.commit()
            self.order_id = order.id
            self.binding_id = binding.id
            self.admin_id = admin.id

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def _load(self, db):
        order = await db.get(Order, self.order_id)
        binding = await db.get(ErpOrderBinding, self.binding_id)
        return order, binding

    async def test_partial_supply_waits_and_persists_snapshots(self):
        gateway = FakeGateway(
            plans=[PlanOrderRecord(
                fid="201", bill_no="PLAN-001", sales_entry_id="1001", sales_order_no="XSDD-001",
                project_no="LX-202608-001", material_code="M-001", quantity="500",
                data_source="1", document_status="C", association_method="sales_entry",
                association_verified=True,
            )],
            documents=[
                _supply("purchase_requisition", "301", "REQ-001", "M-304", requested="200"),
                _supply("purchase_order", "302", "PO-001", "M-304", received="120"),
                _supply("purchase_order", "303", "PO-002", "M-304", received="80"),
                _supply("outsource_order", "304", "SUB-001", "M-510", quantity="300", received="260"),
                _supply("production_order", "305", "MO-001", "M-772", quantity="500", received="500"),
            ],
        )
        async with self.sessions() as db:
            result = await erp_service.refresh_material_sync(
                db, self.order_id, gateway=gateway, trigger="periodic", material_interval_minutes=15,
            )
            await db.commit()
            self.assertEqual("waiting", result["status"])
            order, binding = await self._load(db)
            self.assertEqual("supply_orders_released", order.current_stage_code)
            self.assertIsNotNone(binding.next_sync_at)
            rows = (await db.execute(select(ErpSupplyDocumentSnapshot))).scalars().all()
            self.assertEqual(5, len(rows))
            po_rows = [r for r in rows if r.document_kind == "purchase_order"]
            self.assertTrue(all(r.parent_id is not None for r in po_rows))
            runs = (await db.execute(select(ErpSyncRun))).scalars().all()
            self.assertEqual(1, len(runs))
            self.assertEqual("success", runs[0].status)

    async def test_full_supply_advances_once_and_re_check_is_skipped(self):
        gateway = FakeGateway(
            plans=[PlanOrderRecord(
                fid="201", bill_no="PLAN-001", sales_entry_id="1001", sales_order_no="XSDD-001",
                project_no="LX-202608-001", material_code="M-001", quantity="500",
                data_source="1", document_status="C", association_method="sales_entry",
                association_verified=True,
            )],
            documents=[
                _supply("purchase_requisition", "301", "REQ-001", "M-304", requested="200"),
                _supply("purchase_order", "302", "PO-001", "M-304", received="200"),
                _supply("outsource_order", "304", "SUB-001", "M-510", quantity="300", received="300"),
                _supply("production_order", "305", "MO-001", "M-772", quantity="500", received="500"),
            ],
        )
        async with self.sessions() as db:
            result = await erp_service.refresh_material_sync(
                db, self.order_id, gateway=gateway, trigger="periodic",
            )
            await db.commit()
            self.assertEqual("advanced", result["status"])
            order, _ = await self._load(db)
            self.assertEqual("material_kitting_confirmed", order.current_stage_code)
            history = (await db.execute(select(OrderHistory).where(OrderHistory.order_id == self.order_id))).scalars().all()
            self.assertEqual(1, len(history))

            second = await erp_service.refresh_material_sync(
                db, self.order_id, gateway=gateway, trigger="periodic",
            )
            self.assertEqual("skipped", second["status"])
            history = (await db.execute(select(OrderHistory).where(OrderHistory.order_id == self.order_id))).scalars().all()
            self.assertEqual(1, len(history), "不应重复写入齐套推进历史")

    async def test_gateway_failure_keeps_previous_snapshots_and_records_error(self):
        async with self.sessions() as db:
            db.add(ErpSupplyDocumentSnapshot(
                binding_id=self.binding_id,
                order_id=self.order_id,
                document_kind="purchase_requisition",
                external_document_id="OLD-301",
                bill_no="OLD-REQ",
                material_code="M-304",
                requested_quantity=Decimal("200"),
            ))
            await db.commit()

        gateway = FakeGateway(error=RuntimeError("金蝶登录失败"))
        async with self.sessions() as db:
            result = await erp_service.refresh_material_sync(
                db, self.order_id, gateway=gateway, trigger="periodic",
            )
            await db.commit()
            self.assertEqual("failed", result["status"])
            rows = (await db.execute(select(ErpSupplyDocumentSnapshot))).scalars().all()
            self.assertEqual(1, len(rows))
            self.assertEqual("OLD-REQ", rows[0].bill_no)
            runs = (await db.execute(select(ErpSyncRun))).scalars().all()
            self.assertEqual("failed", runs[0].status)
            self.assertIn("金蝶登录失败", runs[0].error_message)

    async def test_completing_erp_submitted_stage_requires_binding(self):
        async with self.sessions() as db:
            order = Order(
                order_no="ERP-BIND-001",
                inquiry_no="XJ-ERP-BIND",
                customer_name="客户",
                current_node_id=3,
                current_stage_code="erp_order_submitted",
                status="in_progress",
                created_by=self.admin_id,
                project_no="LX-202608-002",
            )
            db.add(order)
            await db.commit()

        async with self.sessions() as db:
            # Seed versioned rule assignees for the published version rules.
            for stage in STAGES:
                rule = (await db.execute(
                    select(WorkflowStageRule).where(WorkflowStageRule.stage_code == stage.code)
                )).scalar_one()
                db.add(WorkflowStageRuleAssignee(stage_rule_id=rule.id, user_id=self.admin_id))
            await db.commit()
            fresh_order = await db.get(Order, order.id)
            admin = await db.get(User, self.admin_id)
            with self.assertRaisesRegex(ValueError, "绑定金蝶销售订单"):
                await order_service.complete_inquiry_stage(db, fresh_order, admin)

    async def test_duplicate_binding_is_rejected_with_friendly_error(self):
        async with self.sessions() as db:
            order = Order(
                order_no="ERP-BIND-002",
                inquiry_no="XJ-ERP-BIND-2",
                customer_name="客户",
                current_node_id=3,
                current_stage_code="erp_order_submitted",
                status="in_progress",
                created_by=self.admin_id,
                project_no="LX-202608-003",
            )
            db.add(order)
            await db.commit()

        class CandidateGateway:
            def __init__(self, fid="102", entry_id="1002"):
                self.fid, self.entry_id = fid, entry_id

            async def get_sales_order(self, fid, entry_id):
                from app.erp.contracts import SalesOrderCandidate
                return SalesOrderCandidate(
                    fid=self.fid, entry_id=self.entry_id, bill_no="XSDD-002", business_unit="事业部",
                    salesperson="业务", order_date="2026-08-01", customer_code="C001",
                    customer_name="客户", customer_grade="A", project_no="LX-202608-001",
                    specification="规格", product_name="产品", product_type=None,
                    material_code="M-001", quantity="500", shipped_quantity="0",
                    remaining_quantity="500", delivery_date="2026-10-15",
                    mrp_status="1", document_status="A",
                )

        async with self.sessions() as db:
            order = await db.get(Order, order.id)
            admin = await db.get(User, self.admin_id)
            # 101/1001 already belongs to the setUp order: cross-order take-over must be rejected.
            with self.assertRaisesRegex(ValueError, "已被其他订单绑定"):
                await erp_service.bind_sales_order(
                    db, order, admin, "101", "1001", gateway=CandidateGateway("101", "1001"),
                )
            await erp_service.bind_sales_order(
                db, order, admin, "102", "1002", gateway=CandidateGateway(),
            )
            await db.commit()

        async with self.sessions() as db:
            order = await db.get(Order, order.id)
            admin = await db.get(User, self.admin_id)
            # Binding advanced the order out of erp_order_submitted; rebinding is invalid.
            with self.assertRaisesRegex(ValueError, "不允许绑定"):
                await erp_service.bind_sales_order(
                    db, order, admin, "102", "1002", gateway=CandidateGateway(),
                )


if __name__ == "__main__":
    unittest.main()
