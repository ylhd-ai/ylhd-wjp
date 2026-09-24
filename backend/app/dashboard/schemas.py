from datetime import datetime
"""Pydantic models for Dashboard API responses."""
from pydantic import BaseModel


class SummaryResponse(BaseModel):
    """Dashboard summary: ???? / ??? / ???? / ???? / ????."""
    today_new: int
    in_progress: int
    abnormal: int
    week_completed: int
    month_completed: int
    month_new: int = 0
    delivery_risk: int = 0
    stage_overdue: int = 0
    pending_tasks: int = 0
    paused_orders: int = 0
    today_completed: int = 0
    erp_sync_abnormal: int = 0
    total_orders: int = 0
    month_amount: float = 0.0


class NodeDistribution(BaseModel):
    """Count of orders at each workflow node."""
    node_id: int
    node_label: str
    count: int


class AvgNodeTime(BaseModel):
    """Average time spent at each node (in hours)."""
    node_id: int
    node_label: str
    avg_hours: float

class StatusDistribution(BaseModel):
    status: str
    label: str
    count: int


class OrderTrendPoint(BaseModel):
    date: str
    new_count: int
    completed_count: int


class RiskOrder(BaseModel):
    id: int
    inquiry_no: str | None = None
    customer_name: str
    current_node_id: int
    node_label: str
    delivery_date: datetime | None = None
    status: str
    risk_type: str


class RecentActivity(BaseModel):
    id: int
    order_id: int
    inquiry_no: str | None = None
    event_label: str
    node_id: int | None = None
    node_label: str
    operator_name: str | None = None
    created_at: datetime | None = None


class RiskOrderPage(BaseModel):
    items: list[RiskOrder]
    total: int
    page: int
    page_size: int


class RecentActivityPage(BaseModel):
    items: list[RecentActivity]
    total: int
    page: int
    page_size: int


class OverviewResponse(BaseModel):
    summary: SummaryResponse
    status_distribution: list[StatusDistribution]
    node_backlog: list[NodeDistribution]
    order_trend: list[OrderTrendPoint]
    risk_orders: list[RiskOrder]
    recent_activity: list[RecentActivity]
    avg_node_time: list[AvgNodeTime]
    recent_activity_total: int = 0
