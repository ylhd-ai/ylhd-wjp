from datetime import datetime, timedelta
"""SQL aggregation queries for the Dashboard."""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, text, case, exists, or_, false
from app.orders.models import Order
from app.orders.dashboard_filters import delivery_risk_condition, month_new_condition, stage_overdue_condition
from app.dashboard.models import DashboardActivity
from app.dashboard.retention import activity_cutoff
from app.auth.models import User
from app.auth.middleware import BUSINESS_ROLES
from app.workflow.graph import NODES
from app.config import get_settings
from app.workflow.config_models import WorkflowStageRule, WorkflowStageRuleAssignee




def _scope_orders(statement, user: User | None):
    """Apply the same order scope used by business users in the order service."""
    if user is None or user.role in BUSINESS_ROLES:
        return statement
    if user.role not in BUSINESS_ROLES:
        return statement.where(false())
    assigned_stage = exists(
        select(1)
        .select_from(WorkflowStageRuleAssignee)
        .join(WorkflowStageRule, WorkflowStageRule.id == WorkflowStageRuleAssignee.stage_rule_id)
        .where(
            WorkflowStageRuleAssignee.user_id == user.id,
            WorkflowStageRule.stage_code == Order.current_stage_code,
        )
    )
    return statement.where(or_(Order.created_by == user.id, assigned_stage))

async def get_summary(db: AsyncSession, user: User | None = None) -> dict:
    """Return dashboard counts within the current business user's order scope."""
    dialect = getattr(getattr(db, "bind", None), "dialect", None)
    is_mysql = getattr(dialect, "name", "") == "mysql"

    def week_cond(col):
        if is_mysql:
            return func.date_format(col, "%Y-%u") == func.date_format(func.now(), "%Y-%u")
        return func.strftime("%Y-%W", col) == func.strftime("%Y-%W", func.now())

    def month_cond(col):
        if is_mysql:
            return func.date_format(col, "%Y-%m") == func.date_format(func.now(), "%Y-%m")
        return func.strftime("%Y-%m", col) == func.strftime("%Y-%m", func.now())

    today_new = await db.scalar(_scope_orders(select(func.count(Order.id)).where(func.date(Order.created_at) == func.current_date()), user))
    abnormal = await db.scalar(_scope_orders(select(func.count(Order.id)).where(Order.status == "rejected"), user))
    in_progress = await db.scalar(_scope_orders(select(func.count(Order.id)).where(Order.status.in_(("pending", "in_progress"))), user))
    week_completed = await db.scalar(_scope_orders(select(func.count(Order.id)).where(Order.status == "completed", week_cond(Order.updated_at)), user))
    month_completed = await db.scalar(_scope_orders(select(func.count(Order.id)).where(Order.status == "completed", month_cond(Order.updated_at)), user))
    pending_tasks = await db.scalar(_scope_orders(select(func.count(Order.id)).where(Order.status == "pending"), user))
    paused_orders = await db.scalar(_scope_orders(select(func.count(Order.id)).where(Order.status == "paused"), user))
    today_completed = await db.scalar(_scope_orders(select(func.count(Order.id)).where(Order.status == "completed", func.date(Order.updated_at) == func.current_date()), user))
    total_orders = await db.scalar(_scope_orders(select(func.count(Order.id)), user))
    month_amount = await db.scalar(_scope_orders(select(func.coalesce(func.sum(Order.amount), 0)).where(Order.status == "completed", month_cond(Order.updated_at)), user))
    now = datetime.utcnow()
    month_new = await db.scalar(_scope_orders(select(func.count(Order.id)).where(month_new_condition()), user))
    delivery_risk = await db.scalar(_scope_orders(select(func.count(Order.id)).where(delivery_risk_condition(now)), user))
    stage_overdue = await db.scalar(_scope_orders(select(func.count(Order.id)).where(stage_overdue_condition(now)), user))

    return {
        "today_new": today_new or 0,
        "abnormal": abnormal or 0,
        "week_completed": week_completed or 0,
        "in_progress": in_progress or 0,
        "month_new": month_new or 0,
        "delivery_risk": delivery_risk or 0,
        "stage_overdue": stage_overdue or 0,
        "month_completed": month_completed or 0,
        "pending_tasks": pending_tasks or 0,
        "paused_orders": paused_orders or 0,
        "today_completed": today_completed or 0,
        "erp_sync_abnormal": 0,
        "total_orders": total_orders or 0,
        "month_amount": float(month_amount or 0),
    }

async def get_node_distribution(db: AsyncSession) -> list[dict]:
    """Return order count per workflow node — always all 6 nodes, even with 0 count."""
    result = await db.execute(
        select(Order.current_node_id, func.count(Order.id))
        .where(Order.current_node_id > 0)
        .group_by(Order.current_node_id)
        .order_by(Order.current_node_id)
    )
    count_map = {row[0]: row[1] for row in result.all()}

    distribution = []
    for node_id in sorted(NODES.keys()):
        distribution.append({
            "node_id": node_id,
            "node_label": NODES[node_id]["label"],
            "count": count_map.get(node_id, 0),
        })
    return distribution


async def get_avg_node_time(db: AsyncSession) -> list[dict]:
    """Return average time (hours) spent at each node. Uses dialect-appropriate SQL."""
    dialect = getattr(getattr(db, "bind", None), "dialect", None)
    is_mysql = getattr(dialect, "name", "") == "mysql"
    if is_mysql:
        sql = text("""
            SELECT oh.from_node,
                AVG(TIMESTAMPDIFF(HOUR, oh.created_at, COALESCE(next_oh.created_at, NOW()))) AS avg_hours
            FROM order_history oh
            LEFT JOIN order_history next_oh
                ON next_oh.order_id = oh.order_id
                AND next_oh.id = (
                    SELECT MIN(id) FROM order_history
                    WHERE order_id = oh.order_id AND id > oh.id
                )
            WHERE oh.from_node IS NOT NULL AND oh.from_node > 0
            GROUP BY oh.from_node ORDER BY oh.from_node
        """)
    else:
        sql = text("""
            SELECT oh.from_node,
                AVG(julianday(COALESCE(next_oh.created_at, 'now')) - julianday(oh.created_at)) * 24 AS avg_hours
            FROM order_history oh
            LEFT JOIN order_history next_oh
                ON next_oh.order_id = oh.order_id
                AND next_oh.id = (
                    SELECT MIN(id) FROM order_history
                    WHERE order_id = oh.order_id AND id > oh.id
                )
            WHERE oh.from_node IS NOT NULL AND oh.from_node > 0
            GROUP BY oh.from_node ORDER BY oh.from_node
        """)
    result = await db.execute(sql)
    avg_map = {int(row[0]): round(float(row[1] or 0), 1) for row in result.all()}
    return [
        {
            "node_id": node_id,
            "node_label": NODES[node_id]["label"],
            "avg_hours": avg_map.get(node_id, 0.0),
        }
        for node_id in sorted(NODES)
    ]

async def get_status_distribution(db: AsyncSession, user: User | None = None) -> list[dict]:
    """Return all user-facing order statuses, including zero counts."""
    labels = {
        "pending": "待处理",
        "in_progress": "处理中",
        "completed": "已完成",
        "rejected": "已驳回",
    }
    result = await db.execute(
        _scope_orders(select(Order.status, func.count(Order.id)).group_by(Order.status), user)
    )
    counts = {status: count for status, count in result.all()}
    return [
        {"status": status, "label": label, "count": int(counts.get(status, 0))}
        for status, label in labels.items()
    ]


async def get_order_trend(db: AsyncSession, days: int = 30) -> list[dict]:
    """Return daily order creation and completion counts for the recent period."""
    today = datetime.utcnow().date()
    first_day = today - timedelta(days=days - 1)
    result = await db.execute(
        select(Order.created_at, Order.updated_at, Order.status).where(
            Order.created_at >= datetime.combine(first_day, datetime.min.time())
        )
    )
    points = {}
    for index in range(days):
        point_date = first_day + timedelta(days=index)
        points[point_date] = {
            "date": point_date.isoformat(),
            "new_count": 0,
            "completed_count": 0,
        }
    for created_at, updated_at, status in result.all():
        if created_at:
            created_date = created_at.date()
            if created_date in points:
                points[created_date]["new_count"] += 1
        if status == "completed" and updated_at:
            completed_date = updated_at.date()
            if completed_date in points:
                points[completed_date]["completed_count"] += 1
    return list(points.values())


async def get_risk_orders_page(db: AsyncSession, page: int = 1, page_size: int = 10) -> dict:
    """Return a paginated list of unfinished orders due within two days."""
    now = datetime.utcnow()
    horizon = now + timedelta(days=2)
    conditions = (
        Order.status != "completed",
        Order.delivery_date.is_not(None),
        Order.delivery_date <= horizon,
    )
    total = await db.scalar(select(func.count(Order.id)).where(*conditions))
    result = await db.execute(
        select(Order)
        .where(*conditions)
        .order_by(Order.delivery_date.asc(), Order.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = [
        {
            "id": order.id,
            "inquiry_no": order.inquiry_no,
            "customer_name": order.customer_name,
            "current_node_id": order.current_node_id,
            "node_label": NODES.get(order.current_node_id, {}).get("label", f"节点{order.current_node_id}"),
            "delivery_date": order.delivery_date,
            "status": order.status,
            "risk_type": "overdue" if order.delivery_date < now else "due_soon",
        }
        for order in result.scalars().all()
    ]
    return {"items": items, "total": int(total or 0), "page": page, "page_size": page_size}


async def get_risk_orders(db: AsyncSession, limit: int = 10) -> list[dict]:
    return (await get_risk_orders_page(db, page=1, page_size=limit))["items"]


async def get_recent_activity_page(db: AsyncSession, page: int = 1, page_size: int = 10) -> dict:
    """Return the paginated seven-day dashboard activity feed."""
    conditions = (DashboardActivity.created_at >= activity_cutoff(),)
    total = await db.scalar(select(func.count(DashboardActivity.id)).where(*conditions))
    result = await db.execute(
        select(DashboardActivity, Order, User.display_name)
        .join(Order, Order.id == DashboardActivity.order_id)
        .outerjoin(User, User.id == DashboardActivity.operator_id)
        .where(*conditions)
        .order_by(DashboardActivity.created_at.desc(), DashboardActivity.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    activities = []
    for history, order, operator_name in result.all():
        node_id = history.to_node if history.to_node and history.to_node > 0 else history.from_node
        if history.action == "submit":
            event_label = "新订单录入"
        elif history.action == "reject":
            event_label = "订单被驳回"
        elif history.action == "skip":
            event_label = f"已跳过 {NODES.get(history.from_node, {}).get('label', f'节点{history.from_node}')}"
        elif history.to_node and history.to_node != history.from_node:
            event_label = f"流转至{NODES.get(history.to_node, {}).get('label', f'节点{history.to_node}')}"
        else:
            event_label = "节点处理完成"
        activities.append({
            "id": history.id,
            "order_id": order.id,
            "inquiry_no": order.inquiry_no,
            "event_label": event_label,
            "node_id": node_id,
            "node_label": NODES.get(node_id, {}).get("label", f"节点{node_id}"),
            "operator_name": operator_name,
            "created_at": history.created_at,
        })
    return {"items": activities, "total": int(total or 0), "page": page, "page_size": page_size}


async def get_recent_activity(db: AsyncSession, limit: int = 10) -> list[dict]:
    return (await get_recent_activity_page(db, page=1, page_size=limit))["items"]


async def get_overview(db: AsyncSession, user: User | None = None) -> dict:
    """Return the complete dashboard payload without leaking user-scoped data."""
    summary = await get_summary(db, user=user)
    status_distribution = await get_status_distribution(db, user=user)
    if user is not None and user.role not in BUSINESS_ROLES:
        return {
            "summary": summary,
            "status_distribution": status_distribution,
            "node_backlog": [],
            "order_trend": [],
            "risk_orders": [],
            "recent_activity": [],
            "recent_activity_total": 0,
            "avg_node_time": [],
        }
    recent_activity_page = await get_recent_activity_page(db)
    return {
        "summary": summary,
        "status_distribution": status_distribution,
        "node_backlog": await get_node_distribution(db),
        "order_trend": await get_order_trend(db),
        "risk_orders": await get_risk_orders(db),
        "recent_activity": recent_activity_page["items"],
        "recent_activity_total": recent_activity_page["total"],
        "avg_node_time": await get_avg_node_time(db),
    }
