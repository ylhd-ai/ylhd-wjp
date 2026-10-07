"""Background read-only MES synchronization."""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.db.session import async_session
from app.developer.service import get_or_create_erp_runtime_config
from app.erp.models import ErpOrderBinding, ErpPlanOrderSnapshot, ErpSupplyDocumentSnapshot
from app.config import get_settings
from app.orders.models import Order
from .client import MesClient
from .service import match_order, maybe_advance_from_mes, sync_progress_window, sync_route

logger = logging.getLogger("mes.sync")


async def _erp_mes_sources(db, erp_binding: ErpOrderBinding) -> list[tuple[str, str]]:
    sources: list[tuple[str, str]] = []
    plan = await db.scalar(
        select(ErpPlanOrderSnapshot)
        .where(ErpPlanOrderSnapshot.binding_id == erp_binding.id)
        .order_by(ErpPlanOrderSnapshot.id.desc())
    )
    if plan is not None and plan.bill_no and plan.material_code:
        sources.append((plan.bill_no, plan.material_code))
    supplies = (await db.execute(
        select(ErpSupplyDocumentSnapshot)
        .where(
            ErpSupplyDocumentSnapshot.binding_id == erp_binding.id,
            ErpSupplyDocumentSnapshot.document_kind == "production_order",
        )
        .order_by(ErpSupplyDocumentSnapshot.id)
    )).scalars().all()
    for supply in supplies:
        if supply.bill_no and supply.material_code:
            sources.append((supply.bill_no, supply.material_code))
    return list(dict.fromkeys(sources))


async def _sync_progress_history(db, client: MesClient, bindings, now: datetime, max_hours: int) -> None:
    step = timedelta(hours=max(1, min(max_hours, 48)))
    windows: set[tuple[datetime, datetime]] = set()
    for binding in bindings:
        start = binding.mes_start_at
        end = min(binding.mes_end_at or now, now)
        if start is None or end <= start:
            start = now - step
            end = now
        cursor = start
        while cursor < end:
            window_end = min(cursor + step, end)
            windows.add((cursor, window_end))
            cursor = window_end
    for start, end in sorted(windows):
        await sync_progress_window(db, start, end, client=client)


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
        sources = await _erp_mes_sources(db, erp_binding)
        for bill_no, material_code in sources:
            try:
                binding = await match_order(db, order.id, bill_no, material_code, client=client)
                if binding is None:
                    continue
                await sync_route(db, binding, client=client)
                matched.append(binding)
            except Exception:
                logger.exception("MES order synchronization failed for order %s", order.id)
    if matched:
        settings = get_settings()
        await _sync_progress_history(
            db,
            client,
            matched,
            now,
            min(int(getattr(settings, "mes_time_window_hours", 48)), 48),
        )
        matched_ids_by_order: dict[int, set[int]] = {}
        for binding in matched:
            matched_ids_by_order.setdefault(binding.order_id, set()).add(binding.id)
        for order_id, binding_ids in matched_ids_by_order.items():
            await maybe_advance_from_mes(db, order_id, synced_binding_ids=binding_ids)
    await db.commit()
    return len({binding.id for binding in matched})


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
