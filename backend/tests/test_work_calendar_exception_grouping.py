"""Regression tests for displaying and deleting date-range exceptions."""

import unittest
from datetime import date

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.admin import calendar_routes, calendar_schemas
from app.auth.models import User
from app.db.session import Base
from app.orders.models import Order  # noqa: F401 - register the orders table for metadata setup


class WorkCalendarExceptionGroupingTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with self.sessions() as db:
            admin = User(wecom_userid="exception-admin", display_name="Exception Admin", password_hash="", role="admin")
            db.add(admin)
            await db.commit()
            self.admin_id = admin.id

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_range_is_listed_as_one_exception(self):
        async with self.sessions() as db:
            admin = await db.get(User, self.admin_id)
            calendar = await calendar_routes.create_calendar(
                calendar_schemas.WorkCalendarCreate(code="range_display", name="Range display"),
                db=db,
                admin=admin,
            )
            await calendar_routes.batch_exceptions(
                calendar.id,
                calendar_schemas.CalendarBatchApply(
                    exception_dates=[date(2026, 9, day) for day in range(25, 31)],
                    exception_type="holiday",
                    description="Mid-autumn break",
                ),
                db=db,
                admin=admin,
            )

            rows = await calendar_routes.list_exceptions(calendar.id, db=db, admin=admin)

            self.assertEqual(1, len(rows))
            self.assertEqual(date(2026, 9, 25), rows[0].range_start_date)
            self.assertEqual(date(2026, 9, 30), rows[0].range_end_date)

    async def test_deleting_listed_range_removes_all_internal_dates(self):
        async with self.sessions() as db:
            admin = await db.get(User, self.admin_id)
            calendar = await calendar_routes.create_calendar(
                calendar_schemas.WorkCalendarCreate(code="range_delete", name="Range delete"),
                db=db,
                admin=admin,
            )
            await calendar_routes.batch_exceptions(
                calendar.id,
                calendar_schemas.CalendarBatchApply(
                    exception_dates=[date(2026, 10, 1), date(2026, 10, 2)],
                    exception_type="holiday",
                ),
                db=db,
                admin=admin,
            )
            rows = await calendar_routes.list_exceptions(calendar.id, db=db, admin=admin)

            await calendar_routes.delete_exception(calendar.id, rows[0].id, db=db, admin=admin)

            self.assertEqual([], await calendar_routes.list_exceptions(calendar.id, db=db, admin=admin))


if __name__ == "__main__":
    unittest.main()
