"""Notification outbox operations for reliable WeChat message delivery.

The outbox pattern guarantees at-least-once delivery: notification
records are written in the same DB transaction as the order state change.
A background worker picks them up asynchronously.
"""
import json
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from app.orders.models import NotificationOutbox, Order
from app.notifications import templates


async def enqueue_approval_notice(
    db: AsyncSession, order: Order, approver_userids: list[str]
) -> None:
    """Insert outbox records to notify approvers of a pending order.

    Called inside the same transaction as order state update.
    """
    notice = templates.approval_notice(
        inquiry_no=order.inquiry_no,
        order_id=order.id,
        node_id=order.current_node_id,
        customer=order.customer_name,
        amount=order.amount,
        wait_minutes=0,
    )
    content = json.dumps(notice, ensure_ascii=False)
    touser = "|".join(approver_userids)

    record = NotificationOutbox(
        order_id=order.id,
        touser=touser,
        msg_type="textcard",
        content=content,
        status="pending",
    )
    db.add(record)


async def enqueue_timeout_reminder(
    db: AsyncSession, order: Order, approver_userids: list[str],
    wait_minutes: int, reminder_count: int,
) -> None:
    """Insert outbox records for a timeout reminder."""
    notice = templates.timeout_reminder(
        inquiry_no=order.inquiry_no,
        order_id=order.id,
        node_id=order.current_node_id,
        wait_minutes=wait_minutes,
        reminder_count=reminder_count,
    )
    content = json.dumps(notice, ensure_ascii=False)
    touser = "|".join(approver_userids)

    record = NotificationOutbox(
        order_id=order.id,
        touser=touser,
        msg_type="textcard",
        content=content,
        status="pending",
    )
    db.add(record)


async def enqueue_stage_sla_reminder(
    db: AsyncSession,
    order: Order,
    recipient_userids: list[str],
    stage_code: str,
    reminder_type: str,
    wait_minutes: int,
) -> NotificationOutbox:
    """Queue a configurable stage reminder without sending it externally.

    The reminder worker owns only the durable outbox write.  A separate,
    explicitly enabled delivery worker is responsible for any future WeCom
    transport, so this helper must not import or call the WeCom client.
    """
    content = json.dumps(
        {
            "title": f"[节点提醒] 询案 {order.inquiry_no or order.order_no}",
            "description": (
                f"当前节点：{stage_code}<br>"
                f"提醒类型：{reminder_type}<br>"
                f"已停留：{wait_minutes} 分钟"
            ),
            "url": f"/orders/{order.id}",
            "btntxt": "查看详情",
        },
        ensure_ascii=False,
    )
    record = NotificationOutbox(
        order_id=order.id,
        touser="|".join(recipient_userids),
        msg_type="textcard",
        content=content,
        status="pending",
    )
    db.add(record)
    await db.flush()
    return record


async def get_pending_outbox(
    db: AsyncSession, limit: int = 50
) -> list[NotificationOutbox]:
    """Fetch pending outbox records for delivery."""
    result = await db.execute(
        select(NotificationOutbox)
        .where(NotificationOutbox.status == "pending")
        .where(NotificationOutbox.retry_count < 5)
        .order_by(NotificationOutbox.created_at.asc())
        .limit(limit)
    )
    return list(result.scalars().all())


async def mark_sent(db: AsyncSession, record_id: int) -> None:
    """Mark an outbox record as successfully sent."""
    await db.execute(
        update(NotificationOutbox)
        .where(NotificationOutbox.id == record_id)
        .values(status="sent")
    )


async def mark_failed(db: AsyncSession, record_id: int) -> None:
    """Increment retry count; mark as failed if max retries reached."""
    record = await db.get(NotificationOutbox, record_id)
    if record is None:
        return
    record.retry_count += 1
    if record.retry_count >= 5:
        record.status = "failed"
    db.add(record)


async def clear_pending(db: AsyncSession, order_id: int) -> None:
    """Delete all pending outbox records for an order (on approval)."""
    from sqlalchemy import delete
    await db.execute(
        delete(NotificationOutbox).where(
            NotificationOutbox.order_id == order_id,
            NotificationOutbox.status == "pending",
        )
    )
