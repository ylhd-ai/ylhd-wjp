"""Periodic consistency scan for the Enterprise WeChat contact directory."""
from __future__ import annotations

import asyncio
import logging

from app.config import get_settings
from app.db.session import async_session
from app.wecom.client import WeComClient
from app.wecom import service

logger = logging.getLogger("wecom.sync")


async def run_wecom_sync_loop() -> None:
    settings = get_settings()
    logger.info("Enterprise WeChat contact scheduler started")
    while True:
        interval = max(settings.wecom_sync_interval_minutes * 60, 60)
        try:
            if settings.wecom_corpid and settings.wecom_contact_secret:
                async with WeComClient() as client:
                    external_users = await client.list_users()
                async with async_session() as db:
                    result = await service.sync_users(db, external_users)
                    await db.commit()
                logger.info("Enterprise WeChat contact sync completed: %s users, %s disabled", result.total, result.disabled)
        except Exception:
            logger.exception("Enterprise WeChat contact sync failed")
        await asyncio.sleep(interval)
