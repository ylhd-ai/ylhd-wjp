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
            self.assertEqual(
                [{"start": "08:00", "end": "12:00"}, {"start": "13:30", "end": "17:30"}],
                [period.model_dump() for period in calendar.weekly_periods[0]],
            )
            exception = await calendar_routes.create_exception(calendar.id, calendar_schemas.CalendarExceptionCreate(exception_date=date(2026, 10, 1)), db=db, admin=admin)
            self.assertEqual("holiday", exception.exception_type)
            rows = await calendar_routes.batch_exceptions(calendar.id, calendar_schemas.CalendarBatchApply(exception_dates=[date(2026, 10, 2), date(2026, 10, 3)], exception_type="makeup_workday"), db=db, admin=admin)
            self.assertEqual(2, len(rows))
            stored = (await db.execute(WorkCalendarException.__table__.select())).all()
            self.assertEqual(3, len(stored))

    async def test_batch_exception_returns_refreshed_server_timestamps(self):
        async with self.sessions() as db:
            admin = await db.get(User, self.admin_id)
            calendar = await calendar_routes.create_calendar(
                calendar_schemas.WorkCalendarCreate(code="batch_refresh_calendar", name="Batch refresh"),
                db=db,
                admin=admin,
            )
            rows = await calendar_routes.batch_exceptions(
                calendar.id,
                calendar_schemas.CalendarBatchApply(exception_dates=[date(2026, 10, 4)], exception_type="holiday"),
                db=db,
                admin=admin,
            )
            self.assertEqual(1, len(rows))
            self.assertIsNotNone(rows[0].created_at)
            self.assertIsNotNone(rows[0].updated_at)

    async def test_update_exception_persists_date_range(self):
        async with self.sessions() as db:
            admin = await db.get(User, self.admin_id)
            calendar = await calendar_routes.create_calendar(
                calendar_schemas.WorkCalendarCreate(code="range_calendar", name="Range calendar"),
                db=db,
                admin=admin,
            )
            created = await calendar_routes.batch_exceptions(
                calendar.id,
                calendar_schemas.CalendarBatchApply(exception_dates=[date(2026, 10, 4)], exception_type="holiday"),
                db=db,
                admin=admin,
            )
            await calendar_routes.create_exception(
                calendar.id,
                calendar_schemas.CalendarExceptionCreate(exception_date=date(2026, 10, 5)),
                db=db,
                admin=admin,
            )
            updated = await calendar_routes.update_exception(
                calendar.id,
                created[0].id,
                calendar_schemas.CalendarExceptionRangeUpdate(
                    start_date=date(2026, 10, 4),
                    end_date=date(2026, 10, 6),
                    exception_type="holiday",
                ),
                db=db,
                admin=admin,
            )
            self.assertEqual(date(2026, 10, 4), updated.range_start_date)
            self.assertEqual(date(2026, 10, 6), updated.range_end_date)
            rows = await calendar_routes.list_exceptions(calendar.id, db=db, admin=admin)
            self.assertEqual(1, len(rows))
            self.assertEqual(date(2026, 10, 4), rows[0].range_start_date)
            self.assertEqual(date(2026, 10, 6), rows[0].range_end_date)

    async def test_delete_exception_removes_the_selected_range(self):
        async with self.sessions() as db:
            admin = await db.get(User, self.admin_id)
            calendar = await calendar_routes.create_calendar(
                calendar_schemas.WorkCalendarCreate(code="delete_range_calendar", name="Delete range calendar"),
                db=db,
                admin=admin,
            )
            rows = await calendar_routes.batch_exceptions(
                calendar.id,
                calendar_schemas.CalendarBatchApply(
                    exception_dates=[date(2026, 10, 7), date(2026, 10, 8)],
                    exception_type="makeup_workday",
                ),
                db=db,
                admin=admin,
            )

            result = await calendar_routes.delete_exception(calendar.id, rows[0].id, db=db, admin=admin)

            self.assertIsNone(result)
            remaining = await calendar_routes.list_exceptions(calendar.id, db=db, admin=admin)
            self.assertEqual([], remaining)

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
