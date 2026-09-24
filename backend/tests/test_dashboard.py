import os
import unittest

from fastapi import HTTPException
from app.auth.middleware import get_sse_current_user
from datetime import datetime, timedelta

os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"
os.environ["DEBUG"] = "false"

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy import select

from app.auth.models import User
from app.dashboard import queries
from app.dashboard.models import DashboardActivity
from app.dashboard.retention import cleanup_recent_activity
from app.db.session import Base
from app.orders.models import Order, OrderHistory
from app.workflow.calendar_models import StageSlaSnapshot


class DashboardOverviewTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_overview_contains_status_risk_recent_and_trend_data(self):
        async with self.sessions() as db:
            user = User(wecom_userid="dashboard-user", display_name="Dashboard User", password_hash="", role="viewer")
            db.add(user)
            await db.flush()
            now = datetime.utcnow()
            orders = [
                Order(order_no="DASH-001", inquiry_no="XJ-DASH-001", customer_name="Active", amount=100, current_node_id=2, status="pending", created_by=user.id, delivery_date=now + timedelta(days=1), created_at=now - timedelta(days=1)),
                Order(order_no="DASH-002", inquiry_no="XJ-DASH-002", customer_name="Done", amount=200, current_node_id=0, status="completed", created_by=user.id, created_at=now - timedelta(days=2), updated_at=now),
                Order(order_no="DASH-003", inquiry_no="XJ-DASH-003", customer_name="Rejected", amount=300, current_node_id=3, status="rejected", created_by=user.id, delivery_date=now - timedelta(days=1), created_at=now),
            ]
            db.add_all(orders)
            await db.flush()
            db.add_all([
                OrderHistory(order_id=orders[0].id, from_node=0, to_node=1, action="submit", operator_id=user.id, created_at=now - timedelta(minutes=2)),
                OrderHistory(order_id=orders[2].id, from_node=2, to_node=3, action="reject", operator_id=user.id, created_at=now),
            ])
            await db.commit()

            overview = await queries.get_overview(db)

            self.assertEqual(3, overview["summary"]["total_orders"])
            self.assertEqual(1, overview["summary"]["pending_tasks"])
            self.assertEqual(0, overview["summary"]["paused_orders"])
            self.assertEqual(1, overview["summary"]["today_completed"])
            self.assertEqual(0, overview["summary"]["erp_sync_abnormal"])
            self.assertEqual(3, sum(item["count"] for item in overview["status_distribution"]))
            self.assertEqual(["XJ-DASH-003", "XJ-DASH-001"], [item["inquiry_no"] for item in overview["risk_orders"]])
            self.assertEqual("XJ-DASH-003", overview["recent_activity"][0]["inquiry_no"])
            self.assertNotIn("order_no", overview["risk_orders"][0])
            self.assertNotIn("order_no", overview["recent_activity"][0])
            self.assertEqual(2, overview["recent_activity_total"])
            self.assertEqual(30, len(overview["order_trend"]))
            self.assertEqual(6, len(overview["avg_node_time"]))
            self.assertEqual(0.0, next(item["avg_hours"] for item in overview["avg_node_time"] if item["node_id"] == 6))
    async def test_dashboard_pages_are_limited_to_ten_and_include_totals(self):
        async with self.sessions() as db:
            user = User(wecom_userid="page-user", display_name="Page User", password_hash="", role="viewer")
            db.add(user)
            await db.flush()
            now = datetime.utcnow()
            orders = [
                Order(order_no=f"PAGE-{index:03d}", customer_name=f"Customer {index}", amount=index, current_node_id=1, status="pending", created_by=user.id, delivery_date=now + timedelta(days=1), created_at=now)
                for index in range(12)
            ]
            db.add_all(orders)
            await db.flush()
            db.add_all([
                OrderHistory(order_id=order.id, from_node=1, to_node=1, action="approve", operator_id=user.id, created_at=now - timedelta(minutes=index))
                for index, order in enumerate(orders)
            ])
            await db.commit()

            risk_page = await queries.get_risk_orders_page(db, page=2, page_size=10)
            activity_page = await queries.get_recent_activity_page(db, page=2, page_size=10)

            self.assertEqual(12, risk_page["total"])
            self.assertEqual(2, len(risk_page["items"]))
            self.assertEqual(12, activity_page["total"])
            self.assertEqual(2, len(activity_page["items"]))

    async def test_summary_counts_month_new_delivery_risk_and_current_stage_overdue(self):
        async with self.sessions() as db:
            user = User(wecom_userid="summary-metric-user", display_name="Summary Metric User", password_hash="", role="viewer")
            db.add(user)
            await db.flush()
            now = datetime.utcnow()
            current_entered_at = now - timedelta(hours=2)
            near_due = Order(order_no="METRIC-NEAR", customer_name="Near", status="in_progress", created_by=user.id, delivery_date=now + timedelta(days=1), current_stage_code="bom_supplement", current_stage_entered_at=current_entered_at)
            overdue_delivery = Order(order_no="METRIC-OVERDUE", customer_name="Overdue", status="in_progress", created_by=user.id, delivery_date=now - timedelta(days=1), current_stage_code="bom_supplement", current_stage_entered_at=now)
            later_delivery = Order(order_no="METRIC-LATER", customer_name="Later", status="in_progress", created_by=user.id, delivery_date=now + timedelta(days=9))
            no_delivery = Order(order_no="METRIC-NO-DATE", customer_name="No Date", status="in_progress", created_by=user.id)
            completed_near_due = Order(order_no="METRIC-COMPLETED", customer_name="Completed", status="completed", created_by=user.id, delivery_date=now + timedelta(days=1), updated_at=now)
            db.add_all([near_due, overdue_delivery, later_delivery, no_delivery, completed_near_due])
            await db.flush()
            db.add_all([
                StageSlaSnapshot(order_id=near_due.id, stage_code="bom_supplement", entered_at=current_entered_at, limit_minutes=60, calendar_mode="natural", deadline_at=now - timedelta(hours=1), recipient_types_json="[]"),
                StageSlaSnapshot(order_id=near_due.id, stage_code="bom_supplement", entered_at=now - timedelta(days=1), limit_minutes=60, calendar_mode="natural", deadline_at=now - timedelta(hours=3), recipient_types_json="[]"),
            ])
            await db.commit()

            summary = await queries.get_summary(db)

            self.assertEqual(5, summary["month_new"])
            self.assertEqual(2, summary["delivery_risk"])
            self.assertEqual(1, summary["stage_overdue"])
    async def test_recent_activity_is_retained_for_seven_days_and_cleanup_is_isolated(self):
        async with self.sessions() as db:
            user = User(wecom_userid="retention-user", display_name="Retention User", password_hash="", role="viewer")
            db.add(user)
            await db.flush()
            now = datetime.utcnow()
            old_order = Order(order_no="RETENTION-OLD", inquiry_no="XJ-RETENTION-OLD", customer_name="Old", amount=1, current_node_id=1, status="pending", created_by=user.id, created_at=now - timedelta(days=8))
            new_order = Order(order_no="RETENTION-NEW", inquiry_no="XJ-RETENTION-NEW", customer_name="New", amount=2, current_node_id=1, status="pending", created_by=user.id, created_at=now)
            db.add_all([old_order, new_order])
            await db.flush()
            old_history = OrderHistory(order_id=old_order.id, from_node=0, to_node=1, action="submit", operator_id=user.id, created_at=now - timedelta(days=8))
            new_history = OrderHistory(order_id=new_order.id, from_node=0, to_node=1, action="submit", operator_id=user.id, created_at=now)
            db.add_all([old_history, new_history])
            await db.commit()

            page = await queries.get_recent_activity_page(db, page=1, page_size=10)
            self.assertEqual(1, page["total"])
            self.assertEqual(["XJ-RETENTION-NEW"], [item["inquiry_no"] for item in page["items"]])

            deleted = await cleanup_recent_activity(db, now=now)
            await db.commit()
            self.assertEqual(1, deleted)
            self.assertIsNotNone(await db.get(OrderHistory, old_history.id))
            self.assertIsNone(
                await db.scalar(
                    select(DashboardActivity.id).where(
                        DashboardActivity.history_id == old_history.id
                    )
                )
            )

    async def test_sse_requires_query_token(self):
        with self.assertRaises(HTTPException) as context:
            await get_sse_current_user(None, None)
        self.assertEqual(401, context.exception.status_code)


if __name__ == "__main__":
    unittest.main()
