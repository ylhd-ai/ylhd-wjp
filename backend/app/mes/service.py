"""MES matching, snapshot synchronization and local detail projection."""
from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.orders.models import Order
from app.orders.service import advance_from_mes
from app.workflow.config_service import get_order_stage_rule
from app.workflow.inquiry_stages import PRODUCT_MANUFACTURING, get_stage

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
    binding = await db.scalar(
        select(MesOrderBinding).where(
            MesOrderBinding.order_id == order_id,
            MesOrderBinding.workorder_no == selected.workorder_no,
        )
    )
    if binding is None:
        binding = MesOrderBinding(order_id=order_id)
        db.add(binding)
    binding.workorder_no = selected.workorder_no
    binding.woid = selected.woid
    binding.mtid = selected.mtid
    binding.route_id = selected.route_id
    binding.mes_status_code = selected.status_code
    binding.mes_status = selected.status_label
    binding.material_code = selected.material_code
    binding.material_name = selected.material_name
    binding.plan_qty = _number(selected.plan_qty)
    binding.mes_start_at = selected.start_time
    binding.mes_end_at = selected.end_time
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
            expected_route_id = binding.route_id or binding.mtid
            if existing.source_route_id == expected_route_id:
                return existing
    route: MesRoute = await client.get_route(binding.mtid, route_id=binding.route_id)
    if existing is None:
        existing = MesRouteSnapshot(binding_id=binding.id, mtid=binding.mtid)
        db.add(existing)
    existing.route_json = json.dumps([step.model_dump() for step in route.steps], ensure_ascii=False)
    existing.source_route_id = route.route_id or binding.route_id or binding.mtid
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


async def get_mes_detail(db: AsyncSession, order_id: int, binding_id: int | None = None) -> MesDetailOut:
    conditions = [MesOrderBinding.order_id == order_id, MesOrderBinding.match_status == "matched"]
    if binding_id is not None:
        conditions.append(MesOrderBinding.id == binding_id)
    binding = await db.scalar(select(MesOrderBinding).where(*conditions).order_by(MesOrderBinding.id))
    if binding is None:
        return MesDetailOut(matched=False)
    route_snapshot = await db.scalar(select(MesRouteSnapshot).where(MesRouteSnapshot.binding_id == binding.id))
    snapshots = (await db.execute(
        select(MesProcedureSnapshot)
        .where(MesProcedureSnapshot.binding_id == binding.id)
        .order_by(MesProcedureSnapshot.procedure_order, MesProcedureSnapshot.id)
    )).scalars().all()
    route_steps = []
    if route_snapshot:
        try:
            route_steps = json.loads(route_snapshot.route_json or "[]")
        except json.JSONDecodeError:
            route_steps = []
    if not route_steps and not snapshots:
        return MesDetailOut(
            matched=True,
            workorder_no=binding.workorder_no,
            material_code=binding.material_code,
            material_name=binding.material_name,
            status=binding.mes_status,
            status_code=binding.mes_status_code,
            plan_qty=binding.plan_qty,
        )
    by_order = {int(item.procedure_order): item for item in snapshots if item.procedure_order is not None}
    completed_orders = {
        int(item.procedure_order)
        for item in snapshots
        if item.procedure_order is not None
        and _number(item.plan_qty) is not None
        and (_number(item.completed_qty) or 0) >= _number(item.plan_qty)
    }
    max_completed_order = max(completed_orders, default=0)
    procedures = []
    for step in route_steps:
        order = int(step.get("procedure_order") or 0)
        snapshot = by_order.get(order)
        if snapshot is not None:
            status = snapshot.status
            plan = snapshot.plan_qty
            completed = snapshot.completed_qty
            arranged = snapshot.arranged_qty
            name = snapshot.procedure_name or step.get("procedure_name") or "未命名工序"
        else:
            status = "completed" if order and order <= max_completed_order else "pending"
            plan = completed = arranged = None
            name = step.get("procedure_name") or "未命名工序"
        procedures.append(MesProcedureOut(order=order, name=str(name), status=status, plan_qty=plan, completed_qty=completed, arranged_qty=arranged))
    known = {item.order for item in procedures}
    for snapshot in snapshots:
        if snapshot.procedure_order in known:
            continue
        procedures.append(MesProcedureOut(
            order=int(snapshot.procedure_order or len(procedures) + 1),
            name=snapshot.procedure_name or "未命名工序",
            status=snapshot.status,
            plan_qty=snapshot.plan_qty,
            completed_qty=snapshot.completed_qty,
            arranged_qty=snapshot.arranged_qty,
        ))
    procedures.sort(key=lambda item: item.order)
    incomplete_orders = [
        item.order for item in procedures
        if item.order
        and item.plan_qty is not None
        and (_number(item.completed_qty) or 0) < (_number(item.plan_qty) or 0)
    ]
    if incomplete_orders:
        target_order = min(incomplete_orders)
    else:
        target_order = max(completed_orders, default=0)
        if not target_order and procedures:
            target_order = next((item.order for item in procedures if item.status == "pending"), procedures[0].order)
    if target_order:
        for item in procedures:
            if item.order < target_order:
                item.status = "completed"
            elif item.order == target_order:
                item.status = "current"
            else:
                item.status = "pending"
    latest_snapshot = max(snapshots, key=lambda item: int(item.procedure_order or 0), default=None)
    plan_qty = _number(binding.plan_qty)
    if plan_qty is None and latest_snapshot and latest_snapshot.plan_qty is not None:
        plan_qty = _number(latest_snapshot.plan_qty)
    completed_qty = _number(latest_snapshot.completed_qty) if latest_snapshot and latest_snapshot.completed_qty is not None else None
    progress = round(completed_qty / plan_qty * 100, 2) if plan_qty and completed_qty is not None else None
    return MesDetailOut(
        matched=True,
        workorder_no=binding.workorder_no,
        status=binding.mes_status,
        status_code=binding.mes_status_code,
        material_code=binding.material_code,
        material_name=binding.material_name,
        plan_qty=plan_qty,
        completed_qty=completed_qty,
        progress_pct=progress,
        procedures=procedures,
        synced_at=max((item.fetched_at for item in snapshots), default=binding.last_matched_at),
        message="",
    )


async def get_mes_details(db: AsyncSession, order_id: int) -> list[MesDetailOut]:
    bindings = (await db.execute(
        select(MesOrderBinding)
        .where(MesOrderBinding.order_id == order_id, MesOrderBinding.match_status == "matched")
        .order_by(MesOrderBinding.id)
    )).scalars().all()
    return [await get_mes_detail(db, order_id, binding_id=binding.id) for binding in bindings]


MES_TERMINAL_STATUSES = frozenset({"已完工", "已结案"})


async def maybe_advance_from_mes(
    db: AsyncSession,
    order_id: int,
    *,
    synced_binding_ids: set[int] | None = None,
) -> bool:
    order = await db.get(Order, order_id)
    if order is None or order.current_stage_code != PRODUCT_MANUFACTURING:
        return False
    rule = await get_order_stage_rule(db, order)
    if not rule.enabled or "mes" not in rule.completion_modes:
        return False
    bindings = (await db.execute(
        select(MesOrderBinding).where(
            MesOrderBinding.order_id == order_id,
            MesOrderBinding.match_status == "matched",
        )
    )).scalars().all()
    if not bindings:
        return False
    if synced_binding_ids is not None and any(binding.id not in synced_binding_ids for binding in bindings):
        return False
    if any(binding.mes_status not in MES_TERMINAL_STATUSES for binding in bindings):
        return False
    stage = get_stage(order.current_stage_code)
    if stage is None:
        return False
    if len(rule.complete_targets) > 1:
        return False
    target_code = next(iter(rule.complete_targets), None) or stage.next_code
    if not target_code:
        return False
    return await advance_from_mes(
        db,
        order,
        expected_stage=stage.code,
        next_stage=target_code,
        reason="MES 工单状态全部为已完工或已结案",
    )
