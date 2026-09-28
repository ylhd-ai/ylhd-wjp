"""Repair active SLA snapshots after enabling working calendars."""
from __future__ import annotations

import asyncio

from app.db.session import async_session, engine
from app.workflow.reminder_service import repair_working_calendar_snapshots


async def main() -> None:
    try:
        async with async_session() as db:
            repaired = await repair_working_calendar_snapshots(db)
            await db.commit()
            print(f"Repaired working-calendar snapshots: {repaired}")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
