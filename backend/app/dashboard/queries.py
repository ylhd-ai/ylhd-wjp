"""SQL aggregation queries for the Dashboard."""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, text, case
from app.orders.models import Order
from app.workflow.graph import NODES
from app.config import get_settings


async def get_summary(db: AsyncSession) -> dict:
    """Return today-new, in-progress, abnormal, week/month completed counts."""
    settings = get_settings()
    is_mysql = "mysql" in settings.database_url

    def week_cond(col):
        if is_mysql:
            return func.date_format(col, "%Y-%u") == func.date_format(func.now(), "%Y-%u")
        return func.strftime("%Y-%W", col) == func.strftime("%Y-%W", func.now())

    def month_cond(col):
        if is_mysql:
            return func.date_format(col, "%Y-%m") == func.date_format(func.now(), "%Y-%m")
        return func.strftime("%Y-%m", col) == func.strftime("%Y-%m", func.now())

    today_new = await db.scalar(
        select(func.count(Order.id)).where(func.date(Order.created_at) == func.current_date())
    )
    abnormal = await db.scalar(
        select(func.count(Order.id)).where(Order.status == "rejected")
    )
    in_progress = await db.scalar(
        select(func.count(Order.id)).where(Order.status != "completed")
    )
    week_completed = await db.scalar(
        select(func.count(Order.id)).where(Order.status == "completed", week_cond(Order.updated_at))
    )
    month_completed = await db.scalar(
        select(func.count(Order.id)).where(Order.status == "completed", month_cond(Order.updated_at))
    )

    return {
        "today_new": today_new or 0,
        "abnormal": abnormal or 0,
        "week_completed": week_completed or 0,
        "in_progress": in_progress or 0,
        "month_completed": month_completed or 0,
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
    settings = get_settings()
    is_mysql = "mysql" in settings.database_url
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