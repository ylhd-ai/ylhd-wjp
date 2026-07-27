"""Order business logic with user-isolation filtering."""
from datetime import datetime
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, text
from app.orders.models import Order, OrderHistory, Approval
from app.orders.filters import week_cond, month_cond
from app.auth.models import User, NodeApprover, NodeTransition
from app.notifications import outbox as notif_outbox
from app.workflow.graph import build_workflow, NODES
from app.workflow.state import OrderState


# 鈹€鈹€ Order number generator 鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€

def _generate_order_no() -> str:
    """Generate unique order number: PO-YYYYMMDD-XXXX."""
    now = datetime.utcnow()
    return f"PO-{now.strftime('%Y%m%d')}-{now.microsecond:04d}"


# 鈹€鈹€ User isolation helpers 鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€

async def _get_approver_node_ids(db: AsyncSession, user_id: int) -> list[int]:
    """Return node IDs the given user can approve."""
    result = await db.execute(
        select(NodeApprover.node_id).where(NodeApprover.user_id == user_id)
    )
    return [row[0] for row in result.all()]


async def _get_allowed_transitions(
    db: AsyncSession, from_node: int
) -> list[int]:
    """Return all valid target nodes from a given node."""
    result = await db.execute(
        select(NodeTransition.to_node).where(NodeTransition.from_node == from_node)
    )
    return [row[0] for row in result.all()]


def _apply_user_filter(stmt, user: User, approver_node_ids: list[int]):
    """Mutate a select() statement to apply role-based filtering.

    - admin:     no filter (see all orders)
    - viewer:    no filter (see all orders, read-only enforced at route level)
    - approver:  only orders at nodes they can approve, or orders they"ve
                  previously approved.
    """
    if user.role == "admin":
        return stmt
    if user.role == "viewer":
        return stmt  # read-only enforced at route level
    # approver: current_node is one they approve OR they approved before
    return stmt.where(
        or_(
            Order.current_node_id.in_(approver_node_ids),
            Order.id.in_(
                select(Approval.order_id).where(
                    Approval.approver_id == user.id
                )
            ),
        )
    )


# 鈹€鈹€ CRUD operations 鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€

async def create_order(
    db: AsyncSession, data: dict, user: User
) -> Order:
    """Create a new order and start the workflow."""
    order = Order(
        order_no=_generate_order_no(),
        customer_name=data["customer_name"],
        product_desc=data.get("product_desc"),
        amount=data.get("amount", 0.0),
        delivery_date=data.get("delivery_date"),
        current_node_id=1,
        status="pending",
        created_by=user.id,
    )
    db.add(order)
    await db.flush()

    # Record creation in order_history
    history = OrderHistory(
        order_id=order.id,
        from_node=0,
        to_node=1,
        action="submit",
        operator_id=user.id,
        comment="璁㈠崟鍒涘缓",
    )
    db.add(history)

    return order


async def get_order(db: AsyncSession, order_id: int) -> Optional[Order]:
    """Get a single order by ID."""
    result = await db.execute(select(Order).where(Order.id == order_id))
    return result.scalar_one_or_none()


async def list_orders(
    db: AsyncSession,
    user: User,
    approver_node_ids: list[int],
    page: int = 1,
    page_size: int = 20,
    status_filter: Optional[str] = None,
    node_filter: Optional[int] = None,
    search: Optional[str] = None,
    filter_type: Optional[str] = None,
    my_approvals: bool = False,
    my_nodes_only: bool = False,
) -> tuple[list[Order], int]:
    """List orders with role-based filtering and pagination."""
    stmt = select(Order)

    if status_filter:
        stmt = stmt.where(Order.status == status_filter)
    if node_filter:
        stmt = stmt.where(Order.current_node_id == node_filter)
    if search:
        stmt = stmt.where(
            or_(
                Order.order_no.ilike(f"%{search}%"),
                Order.customer_name.ilike(f"%{search}%"),
            )
        )
    if filter_type == "today_new":
        stmt = stmt.where(func.date(Order.created_at) == func.current_date())
    elif filter_type == "in_progress":
        stmt = stmt.where(Order.status != "completed")
    elif filter_type == "abnormal":
        stmt = stmt.where(Order.status == "rejected")
    elif filter_type == "week_completed":
        stmt = stmt.where(and_(Order.status == "completed", week_cond(Order.updated_at)))
    elif filter_type == "month_completed":
        stmt = stmt.where(and_(Order.status == "completed", month_cond(Order.updated_at)))

    # Apply scope filter
    if my_nodes_only:
        if user.role != "admin":
            stmt = stmt.where(Order.current_node_id.in_(approver_node_ids))
    elif my_approvals:
        stmt = stmt.where(
            Order.id.in_(
                select(Approval.order_id).where(Approval.approver_id == user.id)
            )
        )
    else:
        stmt = _apply_user_filter(stmt, user, approver_node_ids)

    # Count
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await db.execute(count_stmt)).scalar() or 0

    # Paginate
    stmt = stmt.order_by(Order.created_at.desc())
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(stmt)
    items = list(result.scalars().all())

    # Attach latest approval data per order for my_approvals mode
    if my_approvals and items:
        order_ids = [o.id for o in items]
        subq = (
            select(
                Approval.order_id,
                func.max(Approval.id).label("max_id")
            )
            .where(
                and_(
                    Approval.order_id.in_(order_ids),
                    Approval.approver_id == user.id
                )
            )
            .group_by(Approval.order_id)
        ).subquery()
        result2 = await db.execute(
            select(Approval).join(subq, Approval.id == subq.c.max_id)
        )
        approval_map = {a.order_id: a for a in result2.scalars().all()}
        for order in items:
            a = approval_map.get(order.id)
            if a:
                order.approval_node_id = a.node_id
                order.approval_action = a.action
                order.approval_at = a.created_at

    return items, total


# 鈹€鈹€ Approval logic 鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€

async def can_approve(
    db: AsyncSession, user: User, order: Order
) -> bool:
    """Check if user can approve this order at its current node."""
    if user.role == "admin":
        return True
    approver_nodes = await _get_approver_node_ids(db, user.id)
    return order.current_node_id in approver_nodes


async def approve_order(
    db: AsyncSession,
    order: Order,
    user: User,
    action: str,
    target_node_id: Optional[int] = None,
    comment: Optional[str] = None,
) -> Order:
    """Approve or reject an order, conditionally routing to a target node."""
    # Validate target node
    allowed = await _get_allowed_transitions(db, order.current_node_id)
    if action == "approve" and target_node_id is not None:
        if target_node_id not in allowed and target_node_id != 0:
            raise ValueError(f"涓嶅厑璁镐粠鑺傜偣 {order.current_node_id} 璺宠浆鍒拌妭鐐?{target_node_id}")

    # Optimistic lock: increment version
    result = await db.execute(
        select(Order).where(
            and_(Order.id == order.id, Order.version == order.version)
        )
    )
    current = result.scalar_one_or_none()
    if current is None:
        raise ValueError("璁㈠崟宸茶浠栦汉澶勭悊锛岃鍒锋柊椤甸潰")

    # Save old node before modification (identity map shares the same object)
    old_node_id = order.current_node_id

    # Update order state
    if target_node_id == 0:
        current.status = "rejected"
    elif action == "reject":
        new_target = max(old_node_id - 1, 1)
        if new_target == old_node_id:
            current.status = "rejected"
        else:
            current.status = "pending"
            current.current_node_id = new_target
            target_node_id = new_target
    else:
        is_final = len(allowed) == 0 or old_node_id == max(NODES.keys())
        if is_final:
            current.status = "completed"
        elif target_node_id is None:
            current.status = "approved"
        else:
            current.status = "pending"
        current.current_node_id = 0 if is_final else (target_node_id or current.current_node_id)
    current.version += 1

    # Record approval
    approval = Approval(
        order_id=order.id,
        node_id=old_node_id,
        approver_id=user.id,
        action=action,
        comment=comment,
    )
    db.add(approval)

    # Record transition history
    target_node = target_node_id if action in ("approve", "reject") else None
    history = OrderHistory(
        order_id=order.id,
        from_node=old_node_id,
        to_node=target_node,
        action=action,
        operator_id=user.id,
        comment=comment,
    )
    db.add(history)

    # Outbox: enqueue notification for the next node's approvers
    if action == "approve" and target_node_id and target_node_id > 0:
        result = await db.execute(
            text(
                "SELECT u.wecom_userid FROM users u "
                "JOIN node_approvers na ON na.user_id = u.id "
                "WHERE na.node_id = :nid AND u.wecom_status = 1"
            ),
            {"nid": target_node_id},
        )
        userids = [row[0] for row in result.all()]
        if userids:
            await notif_outbox.enqueue_approval_notice(db, current, userids)

    return current


async def get_order_history(
    db: AsyncSession, order_id: int
):
    """Return the full transition history for an order, with operator names."""
    from app.auth.models import User
    result = await db.execute(
        select(OrderHistory, User.display_name.label("operator_name"))
        .outerjoin(User, OrderHistory.operator_id == User.id)
        .where(OrderHistory.order_id == order_id)
        .order_by(OrderHistory.created_at.asc())
    )
    rows = result.all()
    histories = []
    for h, op_name in rows:
        d = {
            "id": h.id, "order_id": h.order_id,
            "from_node": h.from_node, "to_node": h.to_node,
            "action": h.action, "operator_id": h.operator_id,
            "operator_name": op_name,
            "comment": h.comment, "created_at": h.created_at,
        }
        histories.append(d)
    return histories
