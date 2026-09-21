import os
import unittest

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite://")

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.auth.models import User
from app.dashboard import queries
from app.db.session import Base
from app.orders.models import Order


class DashboardScopeTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with self.sessions() as db:
            self.user = User(wecom_userid="scope-user", display_name="Scope User", password_hash="", role="user")
            other = User(wecom_userid="other-user", display_name="Other User", password_hash="", role="user")
            db.add_all([self.user, other])
            await db.flush()
            db.add_all([
                Order(order_no="SCOPE-1", customer_name="本人订单", created_by=self.user.id, status="in_progress"),
                Order(order_no="SCOPE-2", customer_name="他人订单", created_by=other.id, status="in_progress"),
            ])
            await db.commit()

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_summary_is_scoped_to_the_business_user(self):
        async with self.sessions() as db:
            user = await db.get(User, self.user.id)
            summary = await queries.get_summary(db, user=user)
            self.assertEqual(1, summary["total_orders"])
            overview = await queries.get_overview(db, user=user)
            self.assertEqual(1, overview["summary"]["total_orders"])
            self.assertEqual([], overview["risk_orders"])
            self.assertEqual([], overview["recent_activity"])


if __name__ == "__main__":
    unittest.main()