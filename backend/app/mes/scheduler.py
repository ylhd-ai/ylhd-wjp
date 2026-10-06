"""Background read-only MES synchronization."""
from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.db.session import async_session
from app.developer.service import get_or_create_erp_runtime_config
from app.erp.models import ErpOrderBinding, ErpPlanOrderSnapshot
from app.config import get_settings
from app.orders.models import Order
from .client import MesClient
from .service import match_order, sync_progress_window, sync_route

logger = logging.getLogger("mes.sync")


async def run_sync_cycle(db, client: MesClient, now: datetime) -> int:
    runtime = await get_or_create_erp_runtime_config(db)
    if not runtime.mes_enabled:
        return 0
    matched = []
    erp_bindings = (await db.execute(select(ErpOrderBinding))).scalars().all()
    for erp_binding in erp_bindings:
        order = await db.get(Order, erp_binding.order_id)
        if order is None or order.status not in ("pending", "in_progress"):
            continue
        snapshot = await db.scalar(select(ErpPlanOrderSnapshot).where(ErpPlanOrderSnapshot.binding_id == erp_binding.id).order_by(ErpPlanOrderSnapshot.id.desc()))
        if snapshot is None or not snapshot.bill_no or not snapshot.material_code:
            continue
        try:
            binding = await match_order(db, order.id, snapshot.bill_no, snapshot.material_code, client=client)
            if binding is None:
                continue
            await sync_route(db, binding, client=client)
            matched.append(binding)
        except Exception:
            logger.exception("MES order synchronization failed for order %s", order.id)
    if matched:
        end_time = now
        await sync_progress_window(db, end_time - timedelta(hours=24), end_time, client=client)
    await db.commit()
    return len(matched)


async def run_mes_sync_loop() -> None:
    settings = get_settings()
    logger.info("MES read-only scheduler started")
    while True:
        try:
            async with async_session() as db:
                runtime = await get_or_create_erp_runtime_config(db)
                await db.commit()
                async with MesClient(settings) as client:
                    processed = await run_sync_cycle(db, client, datetime.now(UTC).replace(tzinfo=None))
                interval = max(1, runtime.mes_sync_interval_minutes) * 60
            if processed:
                logger.info("MES cycle synchronized %s order(s)", processed)
        except Exception:
            logger.exception("MES sync cycle failed")
            interval = 300
        await asyncio.sleep(interval)
