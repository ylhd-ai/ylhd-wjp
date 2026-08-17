"""Data export utilities: CSV and Parquet format."""
import csv
import io
import os
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from app.orders.models import Order, OrderHistory, Approval


async def export_orders_csv(db: AsyncSession) -> str:
    """Export all orders as CSV string."""
    result = await db.execute(select(Order).order_by(Order.created_at.desc()))
    orders = result.scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "inquiry_no", "customer_name", "product_desc", "amount",
        "current_node", "status", "created_at",
    ])
    for o in orders:
        writer.writerow([
            o.inquiry_no, o.customer_name, o.product_desc,
            o.amount, o.current_node_id, o.status,
            o.created_at.isoformat() if o.created_at else "",
        ])
    return output.getvalue()


async def export_order_history_csv(db: AsyncSession) -> str:
    """Export order transition history as CSV string."""
    result = await db.execute(
        select(OrderHistory).order_by(OrderHistory.created_at.asc())
    )
    records = result.scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "order_id", "from_node", "to_node", "action",
        "operator_id", "comment", "created_at",
    ])
    for h in records:
        writer.writerow([
            h.order_id, h.from_node, h.to_node, h.action,
            h.operator_id, h.comment,
            h.created_at.isoformat() if h.created_at else "",
        ])
    return output.getvalue()


def save_export(content: str, prefix: str, fmt: str = "csv") -> str:
    """Save export content to archive/exports/ with timestamp."""
    archive_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
        "archive", "exports",
    )
    os.makedirs(archive_dir, exist_ok=True)
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"{prefix}_{ts}.{fmt}"
    filepath = os.path.join(archive_dir, filename)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    return filepath
