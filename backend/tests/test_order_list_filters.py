import os
import unittest
from datetime import datetime, timedelta

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite://")

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.auth.models import User
from app.db.session import Base
from app.orders import service
from app.orders.models import Order
from app.workflow.calendar_models import StageSlaSnapshot


class OrderListDashboardFilterTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_dashboard_filters_return_only_matching_orders(self):
        async with self.sessions() as db:
            user = User(wecom_userid="filter-user", display_name="Filter User", password_hash="", role="user")
            db.add(user)
            await db.flush()
            now = datetime.utcnow()
            current_entered_at = now - timedelta(hours=2)
            near_due = Order(order_no="FILTER-NEAR", customer_name="Near", status="in_progress", created_by=user.id, delivery_date=now + timedelta(days=1), current_stage_code="bom_supplement", current_stage_entered_at=current_entered_at)
            overdue_delivery = Order(order_no="FILTER-OVERDUE", customer_name="Overdue", status="pending", created_by=user.id, delivery_date=now - timedelta(days=1))
            outside_window = Order(order_no="FILTER-LATER", customer_name="Later", status="in_progress", created_by=user.id, delivery_date=now + timedelta(days=9))
            no_delivery = Order(order_no="FILTER-NO-DATE", customer_name="No Date", status="in_progress", created_by=user.id)
            completed = Order(order_no="FILTER-COMPLETED", customer_name="Completed", status="completed", created_by=user.id, delivery_date=now + timedelta(days=1), updated_at=now)
            prior_month = Order(order_no="FILTER-OLD", customer_name="Old", status="in_progress", created_by=user.id, created_at=now - timedelta(days=40))
            db.add_all([near_due, overdue_delivery, outside_window, no_delivery, completed, prior_month])
            await db.flush()
            db.add_all([
                StageSlaSnapshot(order_id=near_due.id, stage_code="bom_supplement", entered_at=current_entered_at, limit_minutes=60, calendar_mode="natural", deadline_at=now - timedelta(hours=1), recipient_types_json="[]"),
                StageSlaSnapshot(order_id=near_due.id, stage_code="bom_supplement", entered_at=now - timedelta(days=1), limit_minutes=60, calendar_mode="natural", deadline_at=now - timedelta(hours=3), recipient_types_json="[]"),
            ])
            await db.commit()

            month_new, month_new_total = await service.list_orders(db, user, filter_type="month_new")
            delivery_risk, delivery_risk_total = await service.list_orders(db, user, filter_type="delivery_risk")
            stage_overdue, stage_overdue_total = await service.list_orders(db, user, filter_type="stage_overdue")

            self.assertEqual(5, month_new_total)
            self.assertEqual({"FILTER-NEAR", "FILTER-OVERDUE", "FILTER-LATER", "FILTER-NO-DATE", "FILTER-COMPLETED"}, {item.order_no for item in month_new})
            self.assertEqual(2, delivery_risk_total)
            self.assertEqual({"FILTER-NEAR", "FILTER-OVERDUE"}, {item.order_no for item in delivery_risk})
            self.assertEqual(1, stage_overdue_total)
            self.assertEqual(["FILTER-NEAR"], [item.order_no for item in stage_overdue])


if __name__ == "__main__":
    unittest.main()
