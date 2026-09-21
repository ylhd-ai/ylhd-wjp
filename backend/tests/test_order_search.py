"""Regression tests for order list search fields."""
import os
import unittest

os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.auth.models import User
from app.db.session import Base
from app.orders import service
from app.orders.models import Order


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
