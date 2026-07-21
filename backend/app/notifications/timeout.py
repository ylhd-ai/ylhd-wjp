"""Redis-backed timeout key management for approval reminders.

Timeout keys follow the pattern:  order:{order_id}:timeout_{reminder_count}
Each key has a TTL equal to the configured timeout window.
When a key expires, Redis sends a keyspace notification that a worker
can pick up to trigger a reminder.
"""
from app.config import get_settings

KEY_PREFIX = "order"
TIMEOUT_SUFFIX = "timeout"


def _build_key(order_id: int, reminder_count: int) -> str:
    """Build a Redis timeout key for an order + reminder index."""
    return f"{KEY_PREFIX}:{order_id}:{TIMEOUT_SUFFIX}_{reminder_count}"


async def set_timeout(
    redis, order_id: int, reminder_count: int
) -> None:
    """Set a timeout key in Redis with auto-expiry.

    The key expires after `timeout_first_minutes` (first reminder) or
    `timeout_repeat_minutes` (subsequent reminders).
    """
    settings = get_settings()
    ttl = (
        settings.timeout_first_minutes * 60
        if reminder_count == 0
        else settings.timeout_repeat_minutes * 60
    )
    key = _build_key(order_id, reminder_count)
    await redis.set(key, str(reminder_count), ex=ttl)


async def clear_timeouts(redis, order_id: int) -> None:
    """Delete all timeout keys for an order (called when order is approved)."""
    keys = []
    cursor = 0
    pattern = f"{KEY_PREFIX}:{order_id}:{TIMEOUT_SUFFIX}_*"
    while True:
        cursor, batch = await redis.scan(cursor, match=pattern, count=100)
        keys.extend(batch)
        if cursor == 0:
            break
    if keys:
        await redis.delete(*keys)


async def get_expired_reminder(redis, key: str) -> tuple[int, int] | None:
    """Parse an expired key into (order_id, reminder_count)."""
    # Key format: order:{order_id}:timeout_{count}
    try:
        parts = key.split(":")
        if len(parts) < 3:
            return None
        order_id = int(parts[1])
        count = int(parts[-1].split("_")[-1])
        return order_id, count
    except (ValueError, IndexError):
        return None