"""Regression tests for order list search fields."""
import os
import unittest

os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.auth.models import User
from app.db.session import Base
from app.orders import service
from app.orders.models import Order
from app.orders.routes import router as orders_router


class OrderSearchTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with self.sessions() as db:
            self.admin = User(
                wecom_userid="order-search-admin",
                display_name="Admin",
                password_hash="",
                role="admin",
            )
            db.add(self.admin)
            await db.flush()
            db.add(Order(
                order_no="SEARCH-001",
                inquiry_no="XJ-001",
                project_no="LX-2026-001",
                customer_name="Example Customer",
                customer_level="A级",
                quantity=8,
                current_node_id=1,
                current_stage_code="inquiry_start",
                status="in_progress",
                created_by=self.admin.id,
            ))
            await db.commit()
            self.admin_id = self.admin.id

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_search_matches_project_number(self):
        async with self.sessions() as db:
            admin = await db.get(User, self.admin_id)
            orders, total = await service.list_orders(db, admin, search="LX-2026-001")
            self.assertEqual(1, total)
            self.assertEqual("LX-2026-001", orders[0].project_no)

    async def test_list_orders_returns_customer_fields_and_creator_name(self):
        async with self.sessions() as db:
            admin = await db.get(User, self.admin_id)
            orders, total = await service.list_orders(db, admin)
            self.assertEqual(1, total)
            self.assertEqual("A级", orders[0].customer_level)
            self.assertEqual(8, orders[0].quantity)
            self.assertEqual("Admin", orders[0].creator_name)
            self.assertIsNotNone(orders[0].created_at)

    def test_inquiry_entry_history_route_is_removed(self):
        self.assertFalse(any(route.path.endswith("/entry-history") for route in orders_router.routes))
