"""ERP binding and synchronization API routes (order-scoped)."""

from dataclasses import asdict
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.auth.middleware import require_business_user
from app.auth.models import User
from app.erp import schemas, service as erp_service
from app.developer.service import get_or_create_erp_runtime_config
from app.erp.gateway import SharedErpGateway
from app.erp.kingdee_client import KingdeeApiError, is_session_expired_error
from app.erp.models import ErpOrderBinding, ErpOrderSnapshot, ErpSupplyDocumentSnapshot, ErpSyncRun
from app.orders import service as order_service
from app.orders.models import Order
from app.orders.routes import _get_order_detail_access
from app.workflow.inquiry_stages import (
    ERP_ORDER_REVIEWED,
    MATERIAL_KITTING_CONFIRMED,
    PMC_CALCULATION_COMPLETE,
    PMC_PRODUCTION_PLAN_RELEASED,
)

router = APIRouter(prefix="/api/orders", tags=["ERP 同步"])


def get_erp_gateway(request: Request) -> SharedErpGateway:
    gateway = getattr(request.app.state, "erp_gateway", None)
    if gateway is None:
        raise HTTPException(status_code=503, detail="ERP 连接尚未初始化")
    return gateway


async def _binding_or_404(db: AsyncSession, order_id: int) -> ErpOrderBinding:
    binding = (await db.execute(
        select(ErpOrderBinding).where(ErpOrderBinding.order_id == order_id)
    )).scalar_one_or_none()
    if binding is None:
        raise HTTPException(status_code=404, detail="订单尚未绑定 ERP 销售订单")
    return binding


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _sync_error(run: ErpSyncRun | None) -> str | None:
    if run is None or run.status != "failed":
        return None
    if _is_erp_connection_error(run.error_message):
        return erp_service.ERP_SYNC_CONNECTION_FAILURE_MESSAGE
    return run.error_message


def _is_erp_connection_error(value: object) -> bool:
    message = str(value or "")
    return (
        message.startswith(erp_service.ERP_SYNC_TECHNICAL_ERROR_PREFIX)
        or is_session_expired_error(message)
        or message.startswith("ERP 会话重连失败")
        or message.startswith("金蝶接口请求失败")
        or message.startswith("金蝶登录失败")
        or message.startswith("金蝶连接配置不完整")
    )


def _sync_result_detail(result: dict) -> str | None:
    error = result.get("error")
    if not error:
        return None
    if _is_erp_connection_error(error):
        return erp_service.ERP_SYNC_CONNECTION_FAILURE_MESSAGE
    return str(error)


def _current_sync_kind(stage_code: str | None) -> str | None:
    if stage_code in (ERP_ORDER_REVIEWED, PMC_CALCULATION_COMPLETE, PMC_PRODUCTION_PLAN_RELEASED):
        return "status"
    if stage_code == MATERIAL_KITTING_CONFIRMED:
        return "material"
    return None

def _doc_out(row: ErpSupplyDocumentSnapshot) -> schemas.ErpSupplyDocOut:
    return schemas.ErpSupplyDocOut(
        id=row.id,
        document_kind=row.document_kind,
        bill_no=row.bill_no,
        material_code=row.material_code,
        material_name=row.material_name,
        document_status_code=row.document_status_code,
        creator_name=row.creator_name,
        requested_quantity=float(row.requested_quantity) if row.requested_quantity is not None else None,
        quantity=float(row.quantity) if row.quantity is not None else None,
        received_quantity=float(row.received_quantity) if row.received_quantity is not None else None,
        expected_date=_iso(row.expected_date),
        business_status=row.business_status,
        association_method=row.association_method,
        eligible_for_auto_transition=row.eligible_for_auto_transition,
        parent_id=row.parent_id,
    )


@router.get("/{order_id}/erp/candidates", response_model=list[schemas.ErpCandidateOut])
async def list_erp_candidates(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
    gateway: SharedErpGateway = Depends(get_erp_gateway),
):
    """List Kingdee sales-order entries matching the order project number."""
    order = await _get_order_detail_access(db, order_id, current_user)
    if order.current_stage_code != "erp_order_submitted":
        raise HTTPException(status_code=422, detail="当前节点不需要绑定 ERP 订单")
    if not (order.project_no or "").strip():
        raise HTTPException(status_code=422, detail="请先填写立项号再查询金蝶订单")
    try:
        candidates = await gateway.find_sales_order_candidates(order.project_no)
    except KingdeeApiError as error:
        raise HTTPException(
            status_code=503,
            detail=erp_service.ERP_SYNC_CONNECTION_FAILURE_MESSAGE,
        ) from error
    return [schemas.ErpCandidateOut(**asdict(candidate)) for candidate in candidates]

@router.post("/{order_id}/erp/auto-bind", response_model=schemas.ErpAutoBindResult)
async def auto_bind_erp_sales_order(order_id: int, db: AsyncSession = Depends(get_db), current_user: User = Depends(require_business_user), gateway: SharedErpGateway = Depends(get_erp_gateway)):
    """Automatically bind one uniquely matched ERP sales-order entry."""
    order = await _get_order_detail_access(db, order_id, current_user)
    if order.current_stage_code != "erp_order_submitted":
        raise HTTPException(status_code=422, detail="\u5f53\u524d\u8282\u70b9\u4e0d\u9700\u8981\u7ed1\u5b9a ERP \u8ba2\u5355")
    if not (order.project_no or "").strip():
        raise HTTPException(status_code=422, detail="\u8bf7\u5148\u586b\u5199\u7acb\u9879\u53f7\u518d\u67e5\u8be2\u91d1\u8776\u8ba2\u5355")
    if not (current_user.role == "admin" or await order_service.can_handle_current_inquiry_stage(db, order, current_user)):
        raise HTTPException(status_code=403, detail="\u60a8\u4e0d\u662f\u5f53\u524d\u8282\u70b9\u7684\u5904\u7406\u4eba")
    try:
        candidates = await gateway.find_sales_order_candidates(order.project_no)
    except KingdeeApiError as error:
        raise HTTPException(status_code=503, detail=erp_service.ERP_SYNC_CONNECTION_FAILURE_MESSAGE) from error
    mode, selected_candidates = erp_service.select_sales_order_candidates(candidates)
    candidate_out = [schemas.ErpCandidateOut(**asdict(candidate)) for candidate in selected_candidates]
    if mode != "auto_bound":
        return schemas.ErpAutoBindResult(mode=mode, candidates=candidate_out)
    selected = selected_candidates[0]
    try:
        await erp_service.bind_sales_order(db, order, current_user, selected.fid, selected.entry_id, gateway=gateway)
    except KingdeeApiError as error:
        raise HTTPException(status_code=503, detail=erp_service.ERP_SYNC_CONNECTION_FAILURE_MESSAGE) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    runtime = await get_or_create_erp_runtime_config(db)
    result = await erp_service.refresh_current_erp_stage(db, order_id, gateway=gateway, trigger="entry", material_interval_minutes=runtime.material_sync_interval_minutes)
    return schemas.ErpAutoBindResult(mode=mode, status=result["status"], detail=_sync_result_detail(result) or "\u5df2\u81ea\u52a8\u7ed1\u5b9a ERP \u9500\u552e\u8ba2\u5355")

@router.post("/{order_id}/erp/bind", response_model=schemas.ErpRefreshResult)
async def bind_erp_sales_order(
    order_id: int,
    body: schemas.ErpBindRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
    gateway: SharedErpGateway = Depends(get_erp_gateway),
):
    order = await _get_order_detail_access(db, order_id, current_user)
    if not (current_user.role == "admin" or await order_service.can_handle_current_inquiry_stage(db, order, current_user)):
        raise HTTPException(status_code=403, detail="您不是当前节点的处理人")
    try:
        await erp_service.bind_sales_order(
            db, order, current_user,
            body.sales_order_fid, body.sales_order_entry_id,
            gateway=gateway,
        )
    except KingdeeApiError as error:
        raise HTTPException(
            status_code=503,
            detail=erp_service.ERP_SYNC_CONNECTION_FAILURE_MESSAGE,
        ) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    runtime = await get_or_create_erp_runtime_config(db)
    result = await erp_service.refresh_current_erp_stage(
        db,
        order_id,
        gateway=gateway,
        trigger="entry",
        material_interval_minutes=runtime.material_sync_interval_minutes,
    )
    return schemas.ErpRefreshResult(
        status=result["status"],
        detail=_sync_result_detail(result) or (
            "ERP 数据正在同步" if result["status"] == "syncing" else None
        ),
    )


@router.get("/{order_id}/erp/detail", response_model=schemas.ErpDetailOut)
async def get_erp_detail(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    order = await _get_order_detail_access(db, order_id, current_user)
    binding = (await db.execute(
        select(ErpOrderBinding).where(ErpOrderBinding.order_id == order_id)
    )).scalar_one_or_none()
    if binding is None:
        return schemas.ErpDetailOut(bound=False)

    snapshot = (await db.execute(
        select(ErpOrderSnapshot)
        .where(ErpOrderSnapshot.binding_id == binding.id)
        .order_by(ErpOrderSnapshot.id.desc())
        .limit(1)
    )).scalar_one_or_none()
    payload: dict = {}
    if snapshot is not None:
        import json
        try:
            payload = json.loads(snapshot.payload_json or "{}")
        except json.JSONDecodeError:
            payload = {}

    docs = (await db.execute(
        select(ErpSupplyDocumentSnapshot)
        .where(ErpSupplyDocumentSnapshot.binding_id == binding.id)
        .order_by(ErpSupplyDocumentSnapshot.id)
    )).scalars().all()

    sync_kind = _current_sync_kind(order.current_stage_code)
    last_run = None
    if sync_kind is not None:
        last_run = (await db.execute(
            select(ErpSyncRun)
            .where(
                ErpSyncRun.binding_id == binding.id,
                ErpSyncRun.sync_kind == sync_kind,
            )
            .order_by(ErpSyncRun.id.desc())
            .limit(1)
        )).scalar_one_or_none()

    return schemas.ErpDetailOut(
        bound=True,
        sales_order_fid=binding.sales_order_fid,
        sales_order_entry_id=binding.sales_order_entry_id,
        sales_order_no=binding.sales_order_no,
        order_date=payload.get("order_date"),
        project_no=payload.get("project_no"),
        specification=payload.get("specification"),
        product_type=payload.get("product_type"),
        shipped_quantity=payload.get("shipped_quantity"),
        remaining_quantity=payload.get("remaining_quantity"),
        bound_by=binding.bound_by,
        bound_at=_iso(binding.bound_at),
        last_status_sync_at=_iso(binding.last_status_sync_at),
        last_material_sync_at=_iso(binding.last_material_sync_at),
        material_ready_at=_iso(binding.material_ready_at),
        material_ready=binding.material_ready_at is not None,
        next_sync_at=_iso(binding.next_sync_at),
        document_status=(snapshot.document_status_code if snapshot is not None else None),
        mrp_status=(snapshot.mrp_status_code if snapshot is not None else None),
        customer_code=payload.get("customer_code"),
        customer_grade=payload.get("customer_grade"),
        business_unit=payload.get("business_unit"),
        salesperson=payload.get("salesperson"),
        customer_name=payload.get("customer_name"),
        quantity=payload.get("quantity"),
        material_code=payload.get("material_code"),
        product_name=payload.get("product_name"),
        delivery_date=payload.get("delivery_date"),
        supply_documents=[_doc_out(row) for row in docs],
        last_error=_sync_error(last_run),
    )


@router.post("/{order_id}/erp/refresh", response_model=schemas.ErpRefreshResult)
async def refresh_erp_sync(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
    gateway: SharedErpGateway = Depends(get_erp_gateway),
):
    """Manually trigger a status or material refresh for one bound order."""
    order = await _get_order_detail_access(db, order_id, current_user)
    if not (current_user.role == "admin" or await order_service.can_handle_current_inquiry_stage(db, order, current_user)):
        raise HTTPException(status_code=403, detail="您不是当前节点的处理人")
    await _binding_or_404(db, order_id)
    runtime = await get_or_create_erp_runtime_config(db)
    result = await erp_service.refresh_current_erp_stage(
        db,
        order_id,
        gateway=gateway,
        trigger="manual",
        material_interval_minutes=runtime.material_sync_interval_minutes,
    )
    return schemas.ErpRefreshResult(
        status=result["status"],
        detail=_sync_result_detail(result) or (
            "ERP 数据正在同步" if result["status"] == "syncing" else
            "ERP 物料已齐套，等待人工确认" if result["status"] == "ready" else
            None if result["status"] == "advanced" else "ERP 物料尚未齐套"
        ),
    )
