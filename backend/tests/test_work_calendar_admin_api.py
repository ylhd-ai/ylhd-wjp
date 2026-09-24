"""Tests for administrator working-calendar maintenance."""

import unittest
from datetime import date

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.admin import calendar_routes, calendar_schemas
from app.auth.models import User
from app.db.session import Base
from app.orders.models import Order  # noqa: F401 - register the orders table for metadata setup
from app.workflow.calendar_models import WorkCalendar, WorkCalendarException


class WorkCalendarAdminApiTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with self.sessions() as db:
            admin = User(wecom_userid="calendar-admin", display_name="Calendar Admin", password_hash="", role="admin")
            db.add(admin)
            await db.commit()
            self.admin_id = admin.id

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_create_edit_and_batch_exception(self):
        async with self.sessions() as db:
            admin = await db.get(User, self.admin_id)
            body = calendar_schemas.WorkCalendarCreate(code="qa_calendar", name="QA 日历", schedule_type="double_rest")
            calendar = await calendar_routes.create_calendar(body, db=db, admin=admin)
            self.assertEqual("double_rest", calendar.schedule_type)
            exception = await calendar_routes.create_exception(calendar.id, calendar_schemas.CalendarExceptionCreate(exception_date=date(2026, 10, 1)), db=db, admin=admin)
            self.assertEqual("holiday", exception.exception_type)
            rows = await calendar_routes.batch_exceptions(calendar.id, calendar_schemas.CalendarBatchApply(exception_dates=[date(2026, 10, 2), date(2026, 10, 3)], exception_type="makeup_workday"), db=db, admin=admin)
            self.assertEqual(2, len(rows))
            stored = (await db.execute(WorkCalendarException.__table__.select())).all()
            self.assertEqual(3, len(stored))

    async def test_big_small_week_requires_anchor(self):
        async with self.sessions() as db:
            admin = await db.get(User, self.admin_id)
            body = calendar_schemas.WorkCalendarCreate(code="invalid_big_small", name="未配置大小周", schedule_type="big_small_week")
            with self.assertRaises(Exception):
                await calendar_routes.create_calendar(body, db=db, admin=admin)


    async def test_update_returns_persisted_calendar_without_lazy_loading(self):
        async with self.sessions() as db:
            admin = await db.get(User, self.admin_id)
            created = await calendar_routes.create_calendar(calendar_schemas.WorkCalendarCreate(code="editable_calendar", name="editable calendar"), db=db, admin=admin)
            stored = await db.get(WorkCalendar, created.id)
            db.expire(stored, ["updated_at"])
            updated = await calendar_routes.update_calendar(created.id, calendar_schemas.WorkCalendarUpdate(code="editable_calendar", name="updated calendar"), db=db, admin=admin)
            self.assertEqual("updated calendar", updated.name)
            self.assertIsNotNone(updated.updated_at)
if __name__ == "__main__":
    unittest.main()
