"""Pydantic models for Dashboard API responses."""
from pydantic import BaseModel


class SummaryResponse(BaseModel):
    """Top-level dashboard summary."""
    today_new: int
    pending_approval: int
    in_progress: int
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