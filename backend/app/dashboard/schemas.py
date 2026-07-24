"""Pydantic models for Dashboard API responses."""
from pydantic import BaseModel


class SummaryResponse(BaseModel):
    """Dashboard summary: ???? / ??? / ???? / ???? / ????."""
    today_new: int
    in_progress: int
    abnormal: int
    week_completed: int
    month_completed: int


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