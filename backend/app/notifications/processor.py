"""Background outbox processor — polls for pending notifications and sends them.

In production, this should run as a Celery worker. For now, it can be
invoked manually or via FastAPI background tasks.
"""
import asyncio
import json
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import async_session
from app.notifications import wecom, outbox

logger = logging.getLogger(__name__)


async def process_pending(limit: int = 50) -> int:
    """Process all pending outbox records: send WeChat messages.

    Returns:
        Number of records successfully processed.
    """
    sent_count = 0
    async with async_session() as db:
        try:
            records = await outbox.get_pending_outbox(db, limit=limit)
            for record in records:
                try:
                    payload = json.loads(record.content)
                    result = await wecom.send_textcard(
                        touser=record.touser,
                        title=payload["title"],
                        description=payload["description"],
                        url=payload["url"],
                        btntxt=payload.get("btntxt", "查看详情"),
                    )
                    if result.get("errcode") == 0:
                        await outbox.mark_sent(db, record.id)
                        sent_count += 1
                    else:
                        await outbox.mark_failed(db, record.id)
                        logger.warning(
                            "WeChat send failed for outbox %s: %s",
                            record.id, result.get("errmsg"),
                        )
                except Exception as exc:
                    await outbox.mark_failed(db, record.id)
                    logger.error(
                        "Exception sending outbox %s: %s", record.id, exc
                    )
            await db.commit()
        except Exception:
            await db.rollback()
            raise
    return sent_count


async def run_loop(interval: int = 5, limit: int = 50):
    """Continuously poll the outbox table every `interval` seconds.

    This is a simple in-process loop; in production, replace with Celery beat.
    """
    logger.info("Outbox processor started (interval=%ss)", interval)
    while True:
        try:
            count = await process_pending(limit=limit)
            if count > 0:
                logger.info("Outbox processed %d records", count)
        except Exception as exc:
            logger.error("Outbox processor error: %s", exc)
        await asyncio.sleep(interval)