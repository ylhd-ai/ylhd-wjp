"""ERP binding and triggered workflow synchronization services."""

from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
import json

from sqlalchemy import delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.erp.contracts import SalesOrderCandidate
from app.erp.kingdee_client import KingdeeApiError
from app.erp.models import (
    ErpOrderBinding, ErpOrderSnapshot, ErpSupplyDocumentSnapshot, ErpSyncRun,
)
from app.erp.status import is_production_plan_status_satisfied
from app.orders.models import Order, OrderHistory
from app.notifications.outbox import enqueue_erp_material_ready_reminder
from app.workflow.config_models import WorkflowStageRule, WorkflowStageRuleAssignee
from app.workflow.inquiry_stages import (
    ERP_ORDER_REVIEWED, MATERIAL_KITTING_CONFIRMED, PLAN_ORDER_APPROVED,
    PMC_CALCULATION_COMPLETE, PMC_PRODUCTION_PLAN_RELEASED, SUPPLY_ORDERS_RELEASED, get_stage,
)


ERP_AUDITED_STATUS_CODES = {"C"}
ERP_AUTO_SYNC_STAGES = frozenset({
    ERP_ORDER_REVIEWED,
    PMC_CALCULATION_COMPLETE,
    PMC_PRODUCTION_PLAN_RELEASED,
    MATERIAL_KITTING_CONFIRMED,
})
ERP_SYNC_LOCK_MINUTES = 5
ERP_SYNC_MAX_CONSECUTIVE_STAGES = 3
ERP_SYNC_CONNECTION_FAILURE_MESSAGE = "ERP 同步连接失败，请稍后重试"
ERP_SYNC_TECHNICAL_ERROR_PREFIX = "ERP_SYNC_TECHNICAL:"

SALES_ORDER_PRODUCT_KEYWORDS = (
    "\u4e00\u4f53\u673a", "\u663e\u793a\u5668", "\u6574\u673a", "\u6846\u8d34", "\u5168\u8d34", "\u6a21\u7ec4", "\u89e6\u6478\u5c4f", "tp",
)


def select_sales_order_candidates(
    candidates: list[SalesOrderCandidate],
) -> tuple[str, list[SalesOrderCandidate]]:
    """Classify project candidates for automatic sales-order binding."""
    if not candidates:
        return "no_candidates", []
    matched = [
        candidate for candidate in candidates
        if any(keyword in candidate.product_name.casefold() for keyword in SALES_ORDER_PRODUCT_KEYWORDS)
    ]
    if len(matched) == 1:
        return "auto_bound", matched
    return ("multiple_matches", matched) if matched else ("no_keyword_match", candidates)

def _normalize_material_code(value: object) -> str:
    return str(value or "").strip()


def is_erp_auto_sync_stage(stage_code: str | None) -> bool:
    return stage_code in ERP_AUTO_SYNC_STAGES


async def _acquire_sync_lock(db: AsyncSession, order_id: int) -> bool:
    now = datetime.now(UTC).replace(tzinfo=None)
    result = await db.execute(
        update(ErpOrderBinding)
        .where(ErpOrderBinding.order_id == order_id)
        .where(or_(
            ErpOrderBinding.sync_lock_until.is_(None),
            ErpOrderBinding.sync_lock_until <= now,
        ))
        .values(sync_lock_until=now + timedelta(minutes=ERP_SYNC_LOCK_MINUTES))
    )
    await db.flush()
    return result.rowcount == 1


async def _release_sync_lock(db: AsyncSession, order_id: int) -> None:
    await db.execute(
        update(ErpOrderBinding)
        .where(ErpOrderBinding.order_id == order_id)
        .values(sync_lock_until=None)
    )
    await db.flush()


async def refresh_current_erp_stage(
    db: AsyncSession,
    order_id: int,
    *,
    gateway: object,
    trigger: str,
    material_interval_minutes: int = 15,
) -> dict:
    """Synchronize the current ERP stage once, including immediate ERP successors.

    The binding lease is shared by entry hooks, manual retries, and the
    scheduler.  A caller that loses the lease must not make another ERP call.
    """
    if not await _acquire_sync_lock(db, order_id):
        return {"status": "syncing"}

    try:
        last_result = {"status": "skipped"}
        for _ in range(ERP_SYNC_MAX_CONSECUTIVE_STAGES):
            order = await db.get(Order, order_id)
            if order is None:
                raise LookupError("订单不存在")
            stage_code = order.current_stage_code
            if stage_code not in ERP_AUTO_SYNC_STAGES:
                return last_result

            if stage_code == MATERIAL_KITTING_CONFIRMED:
                last_result = await refresh_material_sync(
                    db,
                    order_id,
                    gateway=gateway,
                    trigger=trigger,
                    material_interval_minutes=material_interval_minutes,
                )
            elif stage_code == PMC_PRODUCTION_PLAN_RELEASED:
                last_result = await refresh_production_plan_sync(
                    db, order_id, gateway=gateway, trigger=trigger,
                )
            else:
                last_result = await refresh_status_sync(
                    db, order_id, gateway=gateway, trigger=trigger,
                )
                binding = (await db.execute(
                    select(ErpOrderBinding).where(ErpOrderBinding.order_id == order_id)
                )).scalar_one()
                if order.current_stage_code == stage_code:
                    binding.last_status_sync_at = datetime.now(UTC).replace(tzinfo=None)
                    await db.flush()

            if last_result["status"] != "advanced":
                return last_result
        return last_result
    finally:
        await _release_sync_lock(db, order_id)


async def bind_sales_order(
    db: AsyncSession,
    order: Order,
    actor: object,
    sales_order_fid: str,
    sales_order_entry_id: str,
    *,
    gateway: object,
) -> ErpOrderBinding:
    """Persist a user-selected sales entry and move to the ERP review wait stage."""
    if order.current_stage_code != "erp_order_submitted":
        raise ValueError("当前节点不允许绑定 ERP 订单")
    existing = (await db.execute(
        select(ErpOrderBinding).where(ErpOrderBinding.order_id == order.id)
    )).scalar_one_or_none()
    if existing is not None:
        raise ValueError("该订单已绑定 ERP 销售订单，如需更换请先解绑")
    taken = (await db.execute(
        select(ErpOrderBinding).where(
            ErpOrderBinding.sales_order_fid == sales_order_fid.strip(),
            ErpOrderBinding.sales_order_entry_id == sales_order_entry_id.strip(),
            ErpOrderBinding.order_id != order.id,
        )
    )).scalar_one_or_none()
    if taken is not None:
        raise ValueError("该金蝶销售订单明细已被其他订单绑定")
    if not sales_order_fid.strip() or not sales_order_entry_id.strip():
        raise ValueError("必须选择一条 ERP 订单明细")
    candidate = await gateway.get_sales_order(sales_order_fid, sales_order_entry_id)
    if candidate is None:
        raise ValueError("所选 ERP 订单明细不存在或已不可用")

    binding = ErpOrderBinding(
        order_id=order.id,
        sales_order_fid=candidate.fid,
        sales_order_entry_id=candidate.entry_id,
        sales_order_no=candidate.bill_no,
        bound_by=actor.id,
    )
    db.add(binding)
    await db.flush()
    db.add(_sales_snapshot(binding, order, candidate))
    await advance_from_erp(db, order, "erp_order_submitted", ERP_ORDER_REVIEWED, "已确认并注入 ERP 订单", action="erp_binding")
    return binding


async def refresh_triggered_status(
    db: AsyncSession,
    order_id: int,
    trigger: str,
    *,
    gateway: object,
) -> bool:
    """Refresh one ERP-decidable stage without rolling back local flow on failure."""
    order = await db.get(Order, order_id)
    if order is None:
        raise LookupError("订单不存在")
    binding = (await db.execute(
        select(ErpOrderBinding).where(ErpOrderBinding.order_id == order_id)
    )).scalar_one_or_none()
    if binding is None:
        raise ValueError("订单尚未绑定 ERP 订单")

    if order.current_stage_code == ERP_ORDER_REVIEWED:
        candidate = await gateway.get_sales_order(binding.sales_order_fid, binding.sales_order_entry_id)
        if candidate is None:
            return False
        db.add(_sales_snapshot(binding, order, candidate))
        binding.last_status_sync_at = datetime.now(UTC).replace(tzinfo=None)
        if candidate.document_status not in ERP_AUDITED_STATUS_CODES:
            return False
        return await advance_from_erp(db, order, ERP_ORDER_REVIEWED, PMC_CALCULATION_COMPLETE, "ERP 订单已审核通过")

    if order.current_stage_code == PMC_CALCULATION_COMPLETE:
        candidate = await gateway.get_sales_order(binding.sales_order_fid, binding.sales_order_entry_id)
        if candidate is None:
            return False
        db.add(_sales_snapshot(binding, order, candidate))
        plans = await gateway.find_plan_orders(candidate.entry_id, candidate.project_no, candidate.material_code)
        binding.last_status_sync_at = datetime.now(UTC).replace(tzinfo=None)
        if not any(plan.association_verified and plan.data_source == "1" for plan in plans):
            return False
        return await advance_from_erp(db, order, PMC_CALCULATION_COMPLETE, PLAN_ORDER_APPROVED, "ERP PMC 运算完成")

    return False


async def refresh_status_sync(
    db: AsyncSession,
    order_id: int,
    *,
    gateway: object,
    trigger: str = "periodic",
) -> dict:
    """Refresh an ERP status stage and persist both success and failure outcomes."""
    order = await db.get(Order, order_id)
    if order is None:
        raise LookupError("order not found")
    binding = (await db.execute(
        select(ErpOrderBinding).where(ErpOrderBinding.order_id == order_id)
    )).scalar_one_or_none()
    if binding is None:
        raise ValueError("ERP binding not found")

    run = ErpSyncRun(
        binding_id=binding.id,
        order_id=order.id,
        trigger=trigger,
        sync_kind="status",
        status="running",
    )
    db.add(run)
    await db.flush()
    try:
        advanced = await refresh_triggered_status(
            db, order_id, trigger, gateway=gateway,
        )
    except KingdeeApiError as error:
        run.status = "failed"
        run.error_message = f"{ERP_SYNC_TECHNICAL_ERROR_PREFIX}{error}"
        run.completed_at = datetime.now(UTC).replace(tzinfo=None)
        await db.flush()
        return {"status": "failed", "error": ERP_SYNC_CONNECTION_FAILURE_MESSAGE}
    except Exception as error:
        run.status = "failed"
        run.error_message = str(error)
        run.completed_at = datetime.now(UTC).replace(tzinfo=None)
        await db.flush()
        return {"status": "failed", "error": str(error)}

    run.status = "success"
    run.completed_at = datetime.now(UTC).replace(tzinfo=None)
    await db.flush()
    return {"status": "advanced" if advanced else "waiting"}


async def advance_from_erp(
    db: AsyncSession,
    order: Order,
    expected_stage: str,
    next_stage: str,
    reason: str,
    *,
    action: str = "erp_sync_transition",
) -> bool:
    """Advance once only when the local stage still matches the ERP expectation."""
    if order.current_stage_code != expected_stage:
        return False
    stage = get_stage(next_stage)
    if stage is None:
        raise ValueError("目标流程节点不存在")
    order.current_stage_code = next_stage
    order.current_node_id = stage.parent_node_id
    order.status = "in_progress"
    order.version += 1
    order.current_stage_entered_at = datetime.now(UTC).replace(tzinfo=None)
    binding = (
        await db.execute(
            select(ErpOrderBinding).where(ErpOrderBinding.order_id == order.id)
        )
    ).scalar_one_or_none()
    if binding is not None:
        if next_stage in (ERP_ORDER_REVIEWED, PMC_CALCULATION_COMPLETE):
            binding.last_status_sync_at = None
        elif next_stage == SUPPLY_ORDERS_RELEASED:
            binding.last_material_sync_at = None
            binding.next_sync_at = None
            binding.sync_lock_until = None
    db.add(OrderHistory(
        order_id=order.id,
        from_node=order.current_node_id,
        to_node=stage.parent_node_id,
        from_stage_code=expected_stage,
        to_stage_code=next_stage,
        action=action,
        operator_id=None,
        comment=reason,
    ))
    await db.flush()
    return True


def _sales_snapshot(binding: ErpOrderBinding, order: Order, candidate: SalesOrderCandidate) -> ErpOrderSnapshot:
    payload = asdict(candidate)
    return ErpOrderSnapshot(
        binding_id=binding.id,
        order_id=order.id,
        document_status_code=candidate.document_status,
        mrp_status_code=candidate.mrp_status,
        payload_json=json.dumps(payload, ensure_ascii=False, sort_keys=True),
    )


def _to_decimal(value: object) -> Decimal | None:
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


async def _latest_sales_payload(db: AsyncSession, binding: ErpOrderBinding) -> dict:
    snapshot = (await db.execute(
        select(ErpOrderSnapshot)
        .where(ErpOrderSnapshot.binding_id == binding.id)
        .order_by(ErpOrderSnapshot.id.desc())
        .limit(1)
    )).scalar_one_or_none()
    if snapshot is None:
        return {}
    try:
        return json.loads(snapshot.payload_json or "{}")
    except json.JSONDecodeError:
        return {}


def _to_datetime(value: object) -> datetime | None:
    if value in (None, ""):
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        for pattern in ("%Y-%m-%d", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S"):
            try:
                return datetime.strptime(text, pattern)
            except ValueError:
                continue
    return None


async def _fetch_supply_documents(
    db: AsyncSession,
    order: Order,
    binding: ErpOrderBinding,
    gateway: object,
    *,
    require_plans: bool = True,
) -> list:
    payload = await _latest_sales_payload(db, binding)
    material_code = str(payload.get("material_code") or "")
    project_no = str(payload.get("project_no") or order.project_no or "")
    plans = await gateway.find_plan_orders(binding.sales_order_entry_id, project_no, material_code)
    material_plans = [
        plan for plan in plans
        if _normalize_material_code(plan.material_code)
        != _normalize_material_code(material_code)
    ]
    if not plans:
        if require_plans:
            raise ValueError("未查询到关联计划订单")
        return []
    return await gateway.find_supply_documents(material_plans)


async def _replace_supply_snapshots(
    db: AsyncSession,
    order: Order,
    binding: ErpOrderBinding,
    documents: list,
) -> list[ErpSupplyDocumentSnapshot]:
    await db.execute(delete(ErpSupplyDocumentSnapshot).where(
        ErpSupplyDocumentSnapshot.binding_id == binding.id
    ))
    await db.flush()
    rows: list[ErpSupplyDocumentSnapshot] = []
    for doc in documents:
        rows.append(ErpSupplyDocumentSnapshot(
            binding_id=binding.id,
            order_id=order.id,
            document_kind=doc.document_type,
            external_document_id=doc.fid,
            external_entry_id=doc.entry_id or "",
            bill_no=doc.bill_no,
            document_status_code=doc.document_status,
            creator_name=doc.creator,
            creator_field_verified=doc.creator_field_verified,
            material_code=doc.material_code,
            material_name=doc.material_name,
            project_no=doc.project_no,
            requested_quantity=_to_decimal(doc.requested_quantity),
            quantity=_to_decimal(doc.quantity),
            received_quantity=_to_decimal(doc.received_quantity),
            expected_date=_to_datetime(doc.expected_date),
            business_status=doc.business_status,
            association_method=doc.association_method,
            association_verified=doc.association_verified,
            payload_json=json.dumps(asdict(doc), ensure_ascii=False, sort_keys=True),
        ))
    db.add_all(rows)
    await db.flush()
    requisition_rows = {r.material_code: r for r in rows if r.document_kind == "purchase_requisition"}
    for row in rows:
        if row.document_kind == "purchase_order" and row.material_code in requisition_rows:
            row.parent_id = requisition_rows[row.material_code].id
        if row.document_kind in ("purchase_order", "outsource_order"):
            row.eligible_for_auto_transition = (
                row.quantity is not None
                and row.received_quantity is not None
                and row.received_quantity >= row.quantity
            )
    await db.flush()
    return rows


async def refresh_production_plan_sync(
    db: AsyncSession,
    order_id: int,
    *,
    gateway: object,
    trigger: str = "periodic",
) -> dict:
    """Refresh self-made orders and advance when every order is released."""
    order = await db.get(Order, order_id)
    if order is None:
        raise LookupError("订单不存在")
    binding = (await db.execute(
        select(ErpOrderBinding).where(ErpOrderBinding.order_id == order_id)
    )).scalar_one_or_none()
    if binding is None:
        raise ValueError("订单尚未绑定 ERP 订单")
    if order.current_stage_code != PMC_PRODUCTION_PLAN_RELEASED:
        return {"status": "skipped", "reason": "订单不在生产计划下达节点"}
    run = ErpSyncRun(
        binding_id=binding.id, order_id=order.id,
        trigger=trigger, sync_kind="status", status="running",
    )
    db.add(run)
    await db.flush()
    try:
        documents = await _fetch_supply_documents(
            db, order, binding, gateway, require_plans=False,
        )
        rows = await _replace_supply_snapshots(db, order, binding, documents)
    except KingdeeApiError as error:
        run.status = "failed"
        run.error_message = f"{ERP_SYNC_TECHNICAL_ERROR_PREFIX}{error}"
        run.completed_at = datetime.now(UTC).replace(tzinfo=None)
        await db.flush()
        return {"status": "failed", "error": ERP_SYNC_CONNECTION_FAILURE_MESSAGE}
    except Exception as error:
        run.status = "failed"
        run.error_message = str(error)
        run.completed_at = datetime.now(UTC).replace(tzinfo=None)
        await db.flush()
        return {"status": "failed", "error": str(error)}
    production_rows = [row for row in rows if row.document_kind == "production_order"]
    released = bool(production_rows) and all(
        is_production_plan_status_satisfied(row.business_status)
        for row in production_rows
    )
    advanced = False
    if released:
        advanced = await advance_from_erp(
            db, order, PMC_PRODUCTION_PLAN_RELEASED, "material_preparation",
            "ERP 自制订单业务状态均为下达",
        )
    run.status = "success"
    run.completed_at = datetime.now(UTC).replace(tzinfo=None)
    await db.flush()
    return {"status": "advanced" if advanced else "waiting", "documents": len(rows)}

async def refresh_material_sync(
    db: AsyncSession,
    order_id: int,
    *,
    gateway: object,
    trigger: str = "periodic",
    material_interval_minutes: int = 15,
) -> dict:
    """Refresh pushed supply documents, persist snapshots and judge kitting readiness.

    Failure keeps the previous snapshots untouched and records the error in
    ErpSyncRun.  A fully satisfied set auto-advances the order into the
    human material-kitting confirmation wait stage exactly once.
    """
    order = await db.get(Order, order_id)
    if order is None:
        raise LookupError("订单不存在")
    binding = (await db.execute(
        select(ErpOrderBinding).where(ErpOrderBinding.order_id == order_id)
    )).scalar_one_or_none()
    if binding is None:
        raise ValueError("订单尚未绑定 ERP 订单")
    if order.current_stage_code != MATERIAL_KITTING_CONFIRMED:
        return {"status": "skipped", "reason": "订单不在物料详情节点"}

    run = ErpSyncRun(
        binding_id=binding.id, order_id=order.id,
        trigger=trigger, sync_kind="material", status="running",
    )
    db.add(run)
    await db.flush()
    now = datetime.now(UTC).replace(tzinfo=None)
    try:
        payload = await _latest_sales_payload(db, binding)
        material_code = str(payload.get("material_code") or "")
        project_no = str(payload.get("project_no") or order.project_no or "")
        plans = await gateway.find_plan_orders(binding.sales_order_entry_id, project_no, material_code)
        material_plans = [
            plan for plan in plans
            if _normalize_material_code(plan.material_code)
            != _normalize_material_code(material_code)
        ]
        documents = await gateway.find_supply_documents(material_plans)
        if not plans:
            raise ValueError("未查询到关联计划订单")
    except KingdeeApiError as error:
        run.status = "failed"
        run.error_message = f"{ERP_SYNC_TECHNICAL_ERROR_PREFIX}{error}"
        run.completed_at = datetime.now(UTC).replace(tzinfo=None)
        await db.flush()
        return {"status": "failed", "error": ERP_SYNC_CONNECTION_FAILURE_MESSAGE}
    except Exception as error:
        run.status = "failed"
        run.error_message = str(error)
        run.completed_at = datetime.now(UTC).replace(tzinfo=None)
        await db.flush()
        return {"status": "failed", "error": str(error)}

    # Rewrite snapshots only after a successful fetch so failures keep history.
    await db.execute(delete(ErpSupplyDocumentSnapshot).where(
        ErpSupplyDocumentSnapshot.binding_id == binding.id
    ))
    await db.flush()

    by_key: dict[tuple[str, str], list[SupplyDocumentRecord]] = {}
    rows: list[ErpSupplyDocumentSnapshot] = []
    for doc in documents:
        record = ErpSupplyDocumentSnapshot(
            binding_id=binding.id,
            order_id=order.id,
            document_kind=doc.document_type,
            external_document_id=doc.fid,
            external_entry_id=doc.entry_id or "",
            bill_no=doc.bill_no,
            document_status_code=doc.document_status,
            creator_name=doc.creator,
            creator_field_verified=doc.creator_field_verified,
            material_code=doc.material_code,
            material_name=doc.material_name,
            project_no=doc.project_no,
            requested_quantity=_to_decimal(doc.requested_quantity),
            quantity=_to_decimal(doc.quantity),
            received_quantity=_to_decimal(doc.received_quantity),
            expected_date=_to_datetime(doc.expected_date),
            business_status=doc.business_status,
            association_method=doc.association_method,
            association_verified=doc.association_verified,
            payload_json=json.dumps(asdict(doc), ensure_ascii=False, sort_keys=True),
        )
        rows.append(record)
        by_key.setdefault((doc.document_type, doc.material_code), []).append(doc)
    db.add_all(rows)
    await db.flush()


    # Keep the requisition parent link for traceability, while readiness ignores
    # requisition aggregates and evaluates each purchase order independently.
    requisition_rows = {r.material_code: r for r in rows if r.document_kind == "purchase_requisition"}
    for row in rows:
        if row.document_kind == "purchase_order" and row.material_code in requisition_rows:
            row.parent_id = requisition_rows[row.material_code].id
    # Each purchase or outsource order is judged independently; self-made
    # orders are displayed here only for the production-plan node.
    for row in rows:
        if row.document_kind in ("purchase_order", "outsource_order"):
            row.eligible_for_auto_transition = (
                row.quantity is not None
                and row.received_quantity is not None
                and row.received_quantity >= row.quantity
            )

    satisfied = [
        row.quantity is not None
        and row.received_quantity is not None
        and row.received_quantity >= row.quantity
        for row in rows
        if row.document_kind in ("purchase_order", "outsource_order")
    ]
    is_ready = bool(satisfied) and all(satisfied)
    was_ready = binding.material_ready_at is not None
    if is_ready:
        if not was_ready:
            binding.material_ready_at = now
            recipients = await _material_ready_recipient_userids(db, order)
            await enqueue_erp_material_ready_reminder(db, order, recipients)
    else:
        binding.material_ready_at = None

    binding.last_material_sync_at = now
    binding.next_sync_at = now + timedelta(minutes=material_interval_minutes)
    binding.sync_lock_until = None
    run.status = "success"
    run.completed_at = datetime.now(UTC).replace(tzinfo=None)
    await db.flush()
    return {"status": "ready" if is_ready else "waiting", "documents": len(rows)}


async def _material_ready_recipient_userids(db: AsyncSession, order: Order) -> list[str]:
    rows = await db.execute(
        select(User.wecom_userid)
        .join(WorkflowStageRuleAssignee, WorkflowStageRuleAssignee.user_id == User.id)
        .join(WorkflowStageRule, WorkflowStageRule.id == WorkflowStageRuleAssignee.stage_rule_id)
        .where(
            WorkflowStageRule.stage_code == MATERIAL_KITTING_CONFIRMED,
            User.is_active.is_(True),
        )
    )
    recipients = set(rows.scalars().all())
    if order.created_by is not None:
        creator = await db.get(User, order.created_by)
        if creator and creator.is_active:
            recipients.add(creator.wecom_userid)
    return sorted(recipient for recipient in recipients if recipient)
