"""Persistence constraints for ERP order and material synchronization."""
import os
import unittest

os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.auth.models import User
from app.db.session import Base
from app.erp.models import (
    ErpOrderBinding,
    ErpOrderSnapshot,
    ErpPlanOrderSnapshot,
    ErpSupplyDocumentSnapshot,
    ErpSyncRun,
)
from app.orders.models import Order


class ErpModelsTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()

    async def _seed_order(self) -> tuple[int, int]:
        async with self.sessions() as db:
            user = User(wecom_userid="erp-handler", display_name="ERP Handler", password_hash="", role="approver")
            db.add(user)
            await db.flush()
            order = Order(order_no="ERP-001", customer_name="Customer", created_by=user.id)
            db.add(order)
            await db.commit()
            return order.id, user.id

    async def test_one_order_cannot_bind_two_sales_order_entries(self) -> None:
        order_id, user_id = await self._seed_order()
        async with self.sessions() as db:
            db.add(ErpOrderBinding(
                order_id=order_id, sales_order_fid="1", sales_order_entry_id="11", bound_by=user_id,
            ))
            await db.flush()
            db.add(ErpOrderBinding(
                order_id=order_id, sales_order_fid="2", sales_order_entry_id="22", bound_by=user_id,
            ))
            with self.assertRaises(IntegrityError):
                await db.flush()
            await db.rollback()

    async def test_purchase_order_snapshot_references_its_requisition_parent(self) -> None:
        order_id, user_id = await self._seed_order()
        async with self.sessions() as db:
            binding = ErpOrderBinding(
                order_id=order_id, sales_order_fid="1", sales_order_entry_id="11", bound_by=user_id,
            )
            db.add(binding)
            await db.flush()
            requisition = ErpSupplyDocumentSnapshot(
                binding_id=binding.id, order_id=order_id, document_kind="purchase_requisition",
                external_document_id="301", external_entry_id="301-1", bill_no="REQ-301",
                association_verified=False, eligible_for_auto_transition=False,
            )
            db.add(requisition)
            await db.flush()
            purchase = ErpSupplyDocumentSnapshot(
                binding_id=binding.id, order_id=order_id, document_kind="purchase_order",
                external_document_id="401", external_entry_id="401-1", bill_no="PO-401",
                parent_id=requisition.id, association_verified=False, eligible_for_auto_transition=False,
            )
            db.add(purchase)
            await db.flush()

            self.assertEqual(requisition.id, purchase.parent_id)
            self.assertEqual("purchase_requisition", requisition.document_kind)
            self.assertEqual("purchase_order", purchase.document_kind)

    def test_all_erp_sync_tables_are_registered(self) -> None:
        self.assertEqual("erp_order_bindings", ErpOrderBinding.__tablename__)
        self.assertEqual("erp_order_snapshots", ErpOrderSnapshot.__tablename__)
        self.assertEqual("erp_plan_order_snapshots", ErpPlanOrderSnapshot.__tablename__)
        self.assertEqual("erp_supply_document_snapshots", ErpSupplyDocumentSnapshot.__tablename__)
        self.assertEqual("erp_sync_runs", ErpSyncRun.__tablename__)