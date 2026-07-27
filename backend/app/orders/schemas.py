"""Pydantic schemas for Order API requests and responses."""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class OrderCreate(BaseModel):
    """Request body for creating a new order."""
    customer_name: str = Field(..., min_length=1, max_length=128)
    product_desc: Optional[str] = None
    amount: float = Field(default=0.0, ge=0)
    delivery_date: Optional[datetime] = None


class OrderResponse(BaseModel):
    """Order data returned to clients."""
    id: int
    order_no: str
    customer_name: str
    product_desc: Optional[str] = None
    amount: float
    delivery_date: Optional[datetime] = None
    current_node_id: int
    status: str
    version: int
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    approval_node_id: Optional[int] = None
    approval_action: Optional[str] = None
    approval_at: Optional[datetime] = None
    can_user_approve: bool = False

    model_config = {"from_attributes": True}


class OrderListResponse(BaseModel):
    """Paginated order list."""
    items: list[OrderResponse]
    total: int
    page: int
    page_size: int


class ApprovalRequest(BaseModel):
    """Request body for approving/rejecting an order."""
    action: str = Field(..., pattern="^(approve|reject)$")   # approve / reject
    target_node_id: Optional[int] = Field(default=None, ge=0, le=6)
    comment: Optional[str] = None


class ApprovalRecord(BaseModel):
    """Single approval record with order summary."""
    id: int
    order_id: int
    order_no: str
    customer_name: str
    amount: float
    node_id: int
    action: str
    comment: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class OrderHistoryResponse(BaseModel):
    """Order transition history record."""
    id: int
    order_id: int
    from_node: Optional[int]
    to_node: Optional[int]
    action: str
    operator_id: Optional[int]
    operator_name: Optional[str] = None
    comment: Optional[str]
    created_at: Optional[datetime]

    model_config = {"from_attributes": True}