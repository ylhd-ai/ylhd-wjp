"""Background scheduler for ERP status and material synchronization."""

import asyncio
import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.config import get_settings
from app.db.session import async_session
from app.developer.service import get_or_create_erp_runtime_config
from app.erp import service as erp_service
from app.erp.kingdee_client import KingdeeClient
from app.erp.models import ErpOrderBinding, ErpSyncRun
from app.orders.models import Order
from app.workflow.inquiry_stages import (
    ERP_ORDER_REVIEWED, PMC_CALCULATION_COMPLETE, SUPPLY_ORDERS_RELEASED,
)

logger = logging.getLogger("erp.sync")
def _status_sync_due(binding, order, now: datetime, interval: timedelta) -> bool:
    if binding.last_status_sync_at is None:
        return True
    if order.current_stage_entered_at and binding.last_status_sync_at < order.current_stage_entered_at:
        return True
    return now - binding.last_status_sync_at >= interval


def _material_sync_due(binding, order, now: datetime) -> bool:
    if binding.last_material_sync_at is None:
        return True
    if order.current_stage_entered_at and binding.last_material_sync_at < order.current_stage_entered_at:
        return True
    return binding.next_sync_at is None or binding.next_sync_at <= now


async def run_sync_cycle(db, gateway, settings, now: datetime) -> int:
    """Scan active bindings once using the persisted runtime configuration."""
    runtime = await get_or_create_erp_runtime_config(db)
    if not runtime.erp_enabled:
        return 0
    processed = 0
    status_interval = timedelta(minutes=runtime.status_sync_interval_minutes)
    bindings = (await db.execute(select(ErpOrderBinding))).scalars().all()
    for binding in bindings:
        order = await db.get(Order, binding.order_id)
        if order is None or order.status not in ("pending", "in_progress"):
            continue
        stage = order.current_stage_code
        if stage in (ERP_ORDER_REVIEWED, PMC_CALCULATION_COMPLETE):
            if not _status_sync_due(binding, order, now, status_interval):
                continue
            try:
                await erp_service.refresh_triggered_status(db, order.id, "periodic", gateway=gateway)
            except Exception as error:
                db.add(ErpSyncRun(
                    binding_id=binding.id,
                    order_id=order.id,
                    trigger="periodic",
                    sync_kind="status",
                    status="failed",
                    error_message=str(error),
                    completed_at=datetime.now(UTC).replace(tzinfo=None),
                ))
                logger.warning("ERP status refresh failed for order %s: %s", order.id, error)
            if order.current_stage_code == stage:
                binding.last_status_sync_at = now
            processed += 1
        elif stage == SUPPLY_ORDERS_RELEASED:
            if not _material_sync_due(binding, order, now):
                continue
            if binding.sync_lock_until is not None and binding.sync_lock_until > now:
                continue
            binding.sync_lock_until = now + timedelta(minutes=5)
            await erp_service.refresh_material_sync(
                db, order.id, gateway=gateway, trigger="periodic",
                material_interval_minutes=runtime.material_sync_interval_minutes,
            )
            processed += 1
        await db.commit()
    return processed


async def run_erp_sync_loop(interval_seconds: int | None = None) -> None:
    """Keep a lightweight loop alive and apply developer changes without restart."""
    settings = get_settings()
    gateway = KingdeeClient(settings)
    interval = interval_seconds
    logger.info("ERP sync scheduler started; runtime settings are read from database")
    while True:
        try:
            async with async_session() as db:
                runtime = await get_or_create_erp_runtime_config(db)
                await db.commit()
                processed = await run_sync_cycle(
                    db, gateway, settings, datetime.now(UTC).replace(tzinfo=None),
                )
                if interval_seconds is None:
                    interval = runtime.material_sync_scan_seconds
            if processed:
                logger.info("ERP sync cycle refreshed %s binding(s)", processed)
        except Exception:
            logger.exception("ERP sync cycle failed")
        await asyncio.sleep(interval or 30)