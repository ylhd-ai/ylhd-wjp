"""Retention and write helpers for the dashboard activity feed."""
import asyncio
import logging
from datetime import datetime, timedelta

from sqlalchemy import delete, exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import async_session
from app.orders.models import OrderHistory
from app.dashboard.models import DashboardActivity

logger = logging.getLogger(__name__)

ACTIVITY_RETENTION_DAYS = 7
ACTIVITY_CLEANUP_INTERVAL_SECONDS = 60 * 60


def activity_cutoff(now: datetime | None = None) -> datetime:
    return (now or datetime.utcnow()) - timedelta(days=ACTIVITY_RETENTION_DAYS)


def add_dashboard_activity(db: AsyncSession, history: OrderHistory) -> DashboardActivity:
    """Queue a dashboard activity row linked to an order history row."""
    activity = DashboardActivity(
        history=history,
        order_id=history.order_id,
        from_node=history.from_node,
        to_node=history.to_node,
        action=history.action,
        operator_id=history.operator_id,
        comment=history.comment,
        created_at=history.created_at,
    )
    db.add(activity)
    return activity


async def backfill_recent_activity(db: AsyncSession, now: datetime | None = None) -> int:
    """Backfill recent legacy history into the dashboard feed once."""
    missing = await db.execute(
        select(OrderHistory).where(
            OrderHistory.created_at >= activity_cutoff(now),
            ~exists(
                select(DashboardActivity.id).where(
                    DashboardActivity.history_id == OrderHistory.id
                )
            ),
        )
    )
    rows = missing.scalars().all()
    for history in rows:
        add_dashboard_activity(db, history)
    await db.flush()
    return len(rows)


async def cleanup_recent_activity(db: AsyncSession, now: datetime | None = None) -> int:
    """Delete only dashboard activity older than the seven-day retention."""
    result = await db.execute(
        delete(DashboardActivity).where(
            DashboardActivity.created_at < activity_cutoff(now)
        )
    )
    await db.flush()
    return int(result.rowcount or 0)


async def initialize_recent_activity(db: AsyncSession) -> tuple[int, int]:
    """Backfill current records and remove expired dashboard records."""
    backfilled = await backfill_recent_activity(db)
    deleted = await cleanup_recent_activity(db)
    await db.commit()
    return backfilled, deleted


async def run_cleanup_loop(interval: int = ACTIVITY_CLEANUP_INTERVAL_SECONDS):
    """Periodically enforce the dashboard activity retention policy."""
    while True:
        try:
            async with async_session() as db:
                deleted = await cleanup_recent_activity(db)
                await db.commit()
                if deleted:
                    logger.info("Removed %s expired dashboard activities", deleted)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Dashboard activity cleanup failed")
        await asyncio.sleep(interval)
