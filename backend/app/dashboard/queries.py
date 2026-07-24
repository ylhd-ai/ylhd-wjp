"""SQL aggregation queries for the Dashboard."""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, text, case
from app.orders.models import Order
from app.workflow.graph import NODES


async def get_summary(db: AsyncSession) -> dict:
    """Return today-new, pending, in-progress, and month-completed counts."""
    # Today new
    today_new = await db.scalar(
        select(func.count(Order.id)).where(
            func.date(Order.created_at) == func.current_date()
        )
    )

    # Abnormal (rejected)
    abnormal = await db.scalar(
        select(func.count(Order.id)).where(Order.status == "rejected")
    )

    # In progress (approved but not completed)
    in_progress = await db.scalar(
        select(func.count(Order.id)).where(Order.status != "completed")
    )

    # This week completed
    week_completed = await db.scalar(
        select(func.count(Order.id)).where(
            Order.status == "completed",
            func.date_format(Order.updated_at, "%Y-%u") == func.date_format(func.now(), "%Y-%u"),
        )
    )

    # This month completed
    month_completed = await db.scalar(
        select(func.count(Order.id)).where(
            Order.status == "completed",
            func.date_format(Order.updated_at, "%Y-%m") == func.date_format(func.now(), "%Y-%m"),
        )
    )

    return {
        "today_new": today_new or 0,
        "abnormal": abnormal or 0,
        "week_completed": week_completed or 0,
        "in_progress": in_progress or 0,
        "month_completed": month_completed or 0,
    }


async def get_node_distribution(db: AsyncSession) -> list[dict]:
    """Return order count per workflow node."""
    result = await db.execute(
        select(Order.current_node_id, func.count(Order.id))
        .where(Order.current_node_id > 0)
        .group_by(Order.current_node_id)
        .order_by(Order.current_node_id)
    )
    distribution = []
    for row in result.all():
        node_id = row[0]
        label = NODES.get(node_id, {}).get("label", f"Node {node_id}")
        distribution.append({
            "node_id": node_id,
            "node_label": label,
            "count": row[1],
        })
    return distribution


async def get_avg_node_time(db: AsyncSession) -> list[dict]:
    """Return average time (hours) spent at each node.

    Computed from order_history transitions: for each order that moved
    through a node, calculate the time difference to the next node.
    Uses raw SQL for MySQL-compatible time functions.
    """
    result = await db.execute(
        text("""
            SELECT
                oh.from_node,
                AVG(
                    julianday(COALESCE(next_oh.created_at, 'now'))
                    - julianday(oh.created_at)
                ) * 24 AS avg_hours
            FROM order_history oh
            LEFT JOIN order_history next_oh
                ON next_oh.order_id = oh.order_id
                AND next_oh.id = (
                    SELECT MIN(id) FROM order_history
                    WHERE order_id = oh.order_id AND id > oh.id
                )
            WHERE oh.from_node IS NOT NULL AND oh.from_node > 0
            GROUP BY oh.from_node
            ORDER BY oh.from_node
        """)
    )
    avg_times = []
    for row in result.all():
        node_id = int(row[0])
        label = NODES.get(node_id, {}).get("label", f"Node {node_id}")
        avg_times.append({
            "node_id": node_id,
            "node_label": label,
            "avg_hours": round(float(row[1] or 0), 1),
        })
    return avg_times