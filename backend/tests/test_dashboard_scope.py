import os
import unittest
from datetime import datetime

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite://")

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.auth.models import User
from app.dashboard import routes
from app.dashboard import queries
from app.db.session import Base
from app.orders.models import Order, OrderHistory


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
            await db.flush()
            first_order = await db.scalar(select(Order).where(Order.order_no == "SCOPE-1"))
            db.add(OrderHistory(
                order_id=first_order.id,
                from_node=1,
                to_node=2,
                action="stage_complete",
                operator_id=self.user.id,
                created_at=datetime.utcnow(),
            ))
            await db.commit()

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_business_users_receive_the_global_dashboard_dataset(self):
        async with self.sessions() as db:
            user = await db.get(User, self.user.id)
            summary = await queries.get_summary(db, user=user)
            self.assertEqual(2, summary["total_orders"])
            overview = await queries.get_overview(db, user=user)
            self.assertEqual(2, overview["summary"]["total_orders"])
            self.assertEqual(6, len(overview["node_backlog"]))
            self.assertEqual(1, len(overview["recent_activity"]))
            node_distribution = await routes.get_node_distribution(db, user)
            recent_activity = await routes.get_recent_activity(
                page=1, page_size=10, db=db, current_user=user
            )
            risk_orders = await routes.get_risk_orders(
                page=1, page_size=10, db=db, current_user=user
            )
            avg_time = await routes.get_avg_time(db, user)

        self.assertEqual(6, len(node_distribution))
        self.assertEqual(1, recent_activity.total)
        self.assertEqual(0, risk_orders.total)
        self.assertEqual(6, len(avg_time))


if __name__ == "__main__":
    unittest.main()
