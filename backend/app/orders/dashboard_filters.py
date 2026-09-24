"""Shared order conditions used by dashboard cards and order-list drill-downs."""

from datetime import datetime, timedelta

from sqlalchemy import and_, exists, select

from app.orders.models import Order
from app.workflow.calendar_models import StageSlaSnapshot


ACTIVE_ORDER_STATUSES = ("pending", "in_progress")


def active_order_condition():
    return Order.status.in_(ACTIVE_ORDER_STATUSES)


def month_new_condition(now: datetime | None = None):
    effective_now = now or datetime.utcnow()
    month_start = effective_now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if month_start.month == 12:
        next_month_start = month_start.replace(year=month_start.year + 1, month=1)
    else:
        next_month_start = month_start.replace(month=month_start.month + 1)
    return and_(Order.created_at >= month_start, Order.created_at < next_month_start)


def delivery_risk_condition(now: datetime | None = None):
    effective_now = now or datetime.utcnow()
    return and_(
        active_order_condition(),
        Order.delivery_date.is_not(None),
        Order.delivery_date < effective_now + timedelta(days=8),
    )


def stage_overdue_condition(now: datetime | None = None):
    effective_now = now or datetime.utcnow()
    return and_(
        active_order_condition(),
        exists(
            select(StageSlaSnapshot.id).where(
                StageSlaSnapshot.order_id == Order.id,
                StageSlaSnapshot.stage_code == Order.current_stage_code,
                StageSlaSnapshot.entered_at == Order.current_stage_entered_at,
                StageSlaSnapshot.deadline_at < effective_now,
            )
        ),
    )
