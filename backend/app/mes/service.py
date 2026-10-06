"""MES matching, snapshot synchronization and local detail projection."""
from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .client import MesClient
from .models import MesOrderBinding, MesProcedureSnapshot, MesRouteSnapshot
from .schemas import MesDetailOut, MesProgress, MesProcedureOut, MesRoute


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _number(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


async def match_order(db: AsyncSession, order_id: int, erp_bill_no: str, material_code: str, *, client: MesClient) -> MesOrderBinding | None:
    existing = await db.scalar(select(MesOrderBinding).where(MesOrderBinding.order_id == order_id, MesOrderBinding.match_status == "matched"))
    if existing is not None:
        return existing
    candidates = await client.filter_workorders({
        "workorderNo": erp_bill_no,
        "materialNo": material_code,
        "pageNum": 1,
        "pageSize": 100,
    })
    expected = str(material_code or "").strip()
    selected = next((item for item in candidates if str(item.material_code or "").strip() == expected), None)
    if selected is None:
        return None
    binding = await db.scalar(select(MesOrderBinding).where(MesOrderBinding.order_id == order_id))
    if binding is None:
        binding = MesOrderBinding(order_id=order_id)
        db.add(binding)
    binding.workorder_no = selected.workorder_no
    binding.woid = selected.woid
    binding.mtid = selected.mtid
    binding.material_code = selected.material_code
    binding.match_status = "matched"
    binding.error_message = None
    binding.last_matched_at = _now()
    await db.flush()
    return binding


async def sync_route(db: AsyncSession, binding: MesOrderBinding, *, client: MesClient) -> MesRouteSnapshot | None:
    if not binding.mtid:
        return None
    existing = await db.scalar(select(MesRouteSnapshot).where(MesRouteSnapshot.binding_id == binding.id))
    if existing is not None and existing.route_json not in ("", "[]", "{}"):
        try:
            cached_route = json.loads(existing.route_json)
        except json.JSONDecodeError:
            cached_route = []
        legacy_route = any(
            isinstance(step, dict)
            and isinstance(step.get("raw"), dict)
            and ("routingsProcedureMsgList" in step["raw"] or "routings_procedure_msg_list" in step["raw"])
            for step in cached_route
        )
        if not legacy_route:
            return existing
    route: MesRoute = await client.get_route(binding.mtid)
    if existing is None:
        existing = MesRouteSnapshot(binding_id=binding.id, mtid=binding.mtid)
        db.add(existing)
    existing.route_json = json.dumps([step.model_dump() for step in route.steps], ensure_ascii=False)
    existing.source_route_id = binding.mtid
    existing.fetched_at = _now()
    binding.last_route_sync_at = existing.fetched_at
    await db.flush()
    return existing


def _status(item: MesProgress) -> str:
    plan = _number(item.plan_qty)
    completed = _number(item.completed_qty) or 0
    arranged = _number(item.arranged_qty) or 0
    if plan is not None and completed >= plan:
        return "completed"
    if arranged > 0:
        return "current"
    return "pending"


async def sync_progress_window(db: AsyncSession, start_time: datetime, end_time: datetime, *, client: MesClient, page_size: int = 500) -> int:
    bindings = (await db.execute(select(MesOrderBinding).where(MesOrderBinding.match_status == "matched"))).scalars().all()
    by_workorder = {binding.workorder_no: binding for binding in bindings}
    if not by_workorder:
        return 0
    page = 1
    saved = 0
    while True:
        response = await client.get_production_progress(start_time, end_time, page, page_size)
        for item in response.items:
            binding = by_workorder.get(item.workorder_no)
            if binding is None or not item.wopid:
                continue
            snapshot = await db.scalar(select(MesProcedureSnapshot).where(MesProcedureSnapshot.binding_id == binding.id, MesProcedureSnapshot.wopid == item.wopid))
            if snapshot is None:
                snapshot = MesProcedureSnapshot(binding_id=binding.id, wopid=item.wopid, workorder_no=item.workorder_no)
                db.add(snapshot)
            snapshot.procedure_order = item.procedure_order
            snapshot.procedure_name = item.procedure_name
            snapshot.plan_qty = _number(item.plan_qty)
            snapshot.arranged_qty = _number(item.arranged_qty)
            snapshot.completed_qty = _number(item.completed_qty)
            snapshot.pending_qty = _number(item.pending_qty)
            snapshot.status = _status(item)
            snapshot.payload_json = json.dumps(item.raw, ensure_ascii=False)
            snapshot.fetched_at = _now()
            binding.last_progress_sync_at = snapshot.fetched_at
            saved += 1
        if not response.has_more:
            break
        page += 1
    await db.flush()
    return saved


async def get_mes_detail(db: AsyncSession, order_id: int) -> MesDetailOut:
    binding = await db.scalar(select(MesOrderBinding).where(MesOrderBinding.order_id == order_id, MesOrderBinding.match_status == "matched"))
    if binding is None:
        return MesDetailOut(matched=False)
    route_snapshot = await db.scalar(select(MesRouteSnapshot).where(MesRouteSnapshot.binding_id == binding.id))
    snapshots = (await db.execute(select(MesProcedureSnapshot).where(MesProcedureSnapshot.binding_id == binding.id).order_by(MesProcedureSnapshot.procedure_order, MesProcedureSnapshot.id))).scalars().all()
    route_steps = []
    if route_snapshot:
        try:
            route_steps = json.loads(route_snapshot.route_json or "[]")
        except json.JSONDecodeError:
            route_steps = []
    if not route_steps and not snapshots:
        return MesDetailOut(matched=False, workorder_no=binding.workorder_no, material_code=binding.material_code)
    by_order = {int(item.procedure_order): item for item in snapshots if item.procedure_order is not None}
    procedures = []
    for step in route_steps:
        order = int(step.get("procedure_order") or 0)
        snapshot = by_order.get(order)
        procedures.append(MesProcedureOut(order=order, name=str(step.get("procedure_name") or (snapshot.procedure_name if snapshot else "未命名工序")), status=snapshot.status if snapshot else "pending", plan_qty=snapshot.plan_qty if snapshot else None, completed_qty=snapshot.completed_qty if snapshot else None, arranged_qty=snapshot.arranged_qty if snapshot else None))
    known = {item.order for item in procedures}
    for snapshot in snapshots:
        if snapshot.procedure_order in known:
            continue
        procedures.append(MesProcedureOut(order=int(snapshot.procedure_order or len(procedures) + 1), name=snapshot.procedure_name or "未命名工序", status=snapshot.status, plan_qty=snapshot.plan_qty, completed_qty=snapshot.completed_qty, arranged_qty=snapshot.arranged_qty))
    procedures.sort(key=lambda item: item.order)
    if procedures and not any(item.status == "current" for item in procedures) and any(item.status == "pending" for item in procedures):
        # A route with no arranged quantity still gets one visible current marker.
        for item in procedures:
            if item.status == "pending":
                item.status = "current"
                break
    plans = [_number(item.plan_qty) for item in snapshots if item.plan_qty is not None]
    completed = [_number(item.completed_qty) or 0 for item in snapshots]
    plan_qty = max(plans) if plans else None
    completed_qty = max(completed) if completed else None
    progress = round(completed_qty / plan_qty * 100, 2) if plan_qty and completed_qty is not None else None
    return MesDetailOut(matched=True, workorder_no=binding.workorder_no, material_code=binding.material_code, plan_qty=plan_qty, completed_qty=completed_qty, progress_pct=progress, procedures=procedures, synced_at=max((item.fetched_at for item in snapshots), default=binding.last_matched_at), message="")
