"""Order management API routes with role-based access control."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, desc
from app.db.session import get_db
from app.auth.models import User
from app.auth.middleware import get_current_user, require_admin, require_approver
from app.orders import schemas, service
from app.orders.models import Order, Approval

router = APIRouter(prefix="/api/orders", tags=["订单管理"])


@router.post("", response_model=schemas.OrderResponse)
async def create_order(
    body: schemas.OrderCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new order, entering node 1 (initial review)."""
    try:
        return await service.create_order(db, body.model_dump(), current_user)
    except ValueError as exc:
        status_code = 403 if "录入权限" in str(exc) else 409
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc


@router.get("", response_model=schemas.OrderListResponse)
async def list_orders(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status: str | None = Query(default=None),
    node: int | None = Query(default=None, ge=1, le=6),
    search: str | None = Query(default=None),
    filter_type: str | None = Query(default=None,
        description="dashboard card filter: today_new/in_progress/abnormal/week_completed/month_completed"),
    my_approvals: bool = Query(default=False),
    my_nodes_only: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List orders with role-based filtering and pagination."""
    approver_node_ids = await service._get_user_approver_node_ids(db, current_user.id)
    items, total = await service.list_orders(
        db, current_user, approver_node_ids, page, page_size, status, node, search, filter_type, my_approvals, my_nodes_only
    )
    return schemas.OrderListResponse(
        items=[schemas.OrderResponse.model_validate(o) for o in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{order_id}", response_model=schemas.OrderResponse)
async def get_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get order detail. Approvers only see orders in their scope."""
    order = await service.get_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")

    # User isolation: approvers can only see their scope
    if current_user.role == "approver":
        approver_nodes = await service._get_user_approver_node_ids(db, current_user.id)
        # Also allow access to orders this approver has previously approved
        result = await db.execute(
            select(Approval).where(
                and_(Approval.order_id == order_id, Approval.approver_id == current_user.id)
            ).limit(1)
        )
        has_approved = result.scalar_one_or_none() is not None
        can_see = (
            order.current_node_id in approver_nodes
            or order.created_by == current_user.id
            or has_approved
        )
        if not can_see:
            raise HTTPException(status_code=404, detail="订单不存在")

    resp = schemas.OrderResponse.model_validate(order)
    resp.can_user_approve = await service.can_approve(db, current_user, order)
    return resp


@router.post("/{order_id}/approve", response_model=schemas.OrderResponse)
async def approve_order(
    order_id: int,
    body: schemas.ApprovalRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_approver),
):
    """Approve or reject an order, dispatching to the multi-level system when applicable."""
    order = await service.get_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")

    # Check permission
    if not await service.can_approve(db, current_user, order):
        raise HTTPException(status_code=403, detail="您无权审批该订单")

    # Execute approval (multi-level aware; falls back to legacy for old orders)
    try:
        updated = await service.approve_order_at_level(
            db, order, current_user,
            action=body.action,
            target_node_id=body.target_node_id,
            reject_target=body.reject_target,
            comment=body.comment,
        )
        await db.refresh(updated)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))

    return updated


@router.get("/{order_id}/level", response_model=schemas.OrderLevelInfo | None)
async def get_order_level(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return the order's current level info (None for legacy orders without
    an entry in order_current_levels)."""
    return await service.get_order_level_info(db, order_id)


@router.get("/{order_id}/approval-flow", response_model=schemas.ApprovalFlowResponse)
async def get_approval_flow(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    flow = await service.get_order_approval_flow(db, order_id)
    if flow is None:
        raise HTTPException(status_code=404, detail="订单不存在")
    return flow


@router.get(
    "/{order_id}/history",
    response_model=list[schemas.OrderHistoryResponse],
)
async def get_history(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get the full transition history for an order."""
    order = await service.get_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    items = await service.get_order_history(db, order_id)
    return [schemas.OrderHistoryResponse.model_validate(h) for h in items]


@router.get("/approvals/my", response_model=list[schemas.ApprovalRecord])
async def my_approval_records(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return current user approval records, newest first."""
    result = await db.execute(
        select(Approval, Order.order_no, Order.customer_name, Order.amount)
        .join(Order, Approval.order_id == Order.id)
        .where(Approval.approver_id == current_user.id)
        .order_by(desc(Approval.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    records = []
    for a, order_no, customer_name, amount in result.all():
        records.append(schemas.ApprovalRecord(
            id=a.id,
            order_id=a.order_id,
            order_no=order_no,
            customer_name=customer_name,
            amount=amount or 0,
            node_id=a.node_id,
            action=a.action,
            comment=a.comment,
            created_at=a.created_at,
        ))
    return records


@router.get("/{order_id}/targets", response_model=list[int])
async def get_allowed_targets(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_approver),
):
    """Get valid jump targets for an order at its current node."""
    order = await service.get_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    return await service._get_allowed_transitions(db, order.current_node_id)