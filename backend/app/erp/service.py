"""ERP binding and triggered workflow synchronization services."""

from dataclasses import asdict
from datetime import UTC, datetime
import json

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.erp.contracts import SalesOrderCandidate
from app.erp.models import ErpOrderBinding, ErpOrderSnapshot
from app.orders.models import Order, OrderHistory
from app.workflow.inquiry_stages import ERP_ORDER_REVIEWED, PLAN_ORDER_APPROVED, PMC_CALCULATION_COMPLETE, get_stage


ERP_AUDITED_STATUS_CODES = {"C"}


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
        plans = await gateway.find_plan_orders(candidate.entry_id, candidate.project_no, candidate.material_code)
        binding.last_status_sync_at = datetime.now(UTC).replace(tzinfo=None)
        if not any(plan.association_verified and plan.data_source == "1" for plan in plans):
            return False
        return await advance_from_erp(db, order, PMC_CALCULATION_COMPLETE, PLAN_ORDER_APPROVED, "ERP PMC 运算完成")

    return False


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
