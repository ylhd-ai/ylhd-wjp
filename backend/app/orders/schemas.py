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


class InquiryCreateResponse(BaseModel):
    id: int
    inquiry_no: str
    customer_name: str
    current_node_id: int
    current_stage_code: str
    status: str

    model_config = {"from_attributes": True}


class OrderResponse(BaseModel):
    """Order data returned to clients."""
    id: int
    inquiry_no: Optional[str] = None
    customer_name: str
    project_no: Optional[str] = None
    product_desc: Optional[str] = None
    amount: float
    delivery_date: Optional[datetime] = None
    current_node_id: int
    current_stage_code: Optional[str] = None
    status: str
    version: int
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    approval_node_id: Optional[int] = None
    approval_action: Optional[str] = None
    approval_at: Optional[datetime] = None
    can_user_approve: bool = False
    can_edit_files: bool = False
    can_complete_stage: bool = False
    can_reject_stage: bool = False
    can_upload_files: bool = False
    workflow_version_no: Optional[int] = None
    completion_target_stage_codes: list[str] = []
    reject_target_stage_codes: list[str] = []

    model_config = {"from_attributes": True}


class OrderListResponse(BaseModel):
    """Paginated order list."""
    items: list[OrderResponse]
    total: int
    page: int
    page_size: int


class EntryHistoryItem(OrderResponse):
    """Order entry history item with the creator display name."""
    creator_name: Optional[str] = None


class EntryHistoryResponse(BaseModel):
    """Paginated order entry history."""
    items: list[EntryHistoryItem]
    total: int
    page: int
    page_size: int

class ApprovalRequest(BaseModel):
    """Request body for approving/rejecting an order."""
    action: str = Field(..., pattern="^(approve|reject)$")   # approve / reject
    target_node_id: Optional[int] = Field(default=None, ge=0, le=6)
    comment: Optional[str] = None
    reject_target: Optional[str] = Field(
        default=None,
        description="current_node_start | prev_level | prev_node (only for reject)"
    )


class MaterialRejectRequest(BaseModel):
    comment: str = Field(..., min_length=1, max_length=2000)


class StageAdvanceRequest(BaseModel):
    target_stage_code: Optional[str] = Field(default=None, min_length=1, max_length=64)
    transition_key: Optional[str] = Field(default=None, min_length=1, max_length=64)


class StageRejectRequest(BaseModel):
    comment: str = Field(..., min_length=1, max_length=2000)
    target_stage_code: Optional[str] = Field(default=None, min_length=1, max_length=64)


class OrderLifecycleRequest(BaseModel):
    action: str = Field(..., pattern="^(pause|resume|terminate|restore)$")
    comment: Optional[str] = Field(default=None, max_length=2000)


class OrderLevelInfo(BaseModel):
    """Current level info for an order (None for legacy orders)."""
    order_id: int
    node_id: int
    level_id: int
    level_version: int = 1
    level_order: int
    level_name: str
    approval_mode: str
    required_count: int
    approved_count: int
    level_status: str
    reject_target: Optional[str] = None

    model_config = {"from_attributes": True}


class ApprovalRecord(BaseModel):
    """Single approval record with order summary."""
    id: int
    order_id: int
    project_no: Optional[str] = None
    inquiry_no: Optional[str] = None
    customer_name: str
    amount: float
    node_id: int
    node_name: Optional[str] = None
    level_order: Optional[int] = None
    level_name: Optional[str] = None
    approver_name: Optional[str] = None
    action: str
    comment: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class ApprovalHistoryResponse(BaseModel):
    """Paginated approval history."""
    items: list[ApprovalRecord]
    total: int
    page: int
    page_size: int


class TransitionRecord(BaseModel):
    """A current user's material-stage completion or rejection."""
    id: int
    order_id: int
    project_no: Optional[str] = None
    inquiry_no: Optional[str] = None
    customer_name: str
    stage_name: str
    operator_name: Optional[str] = None
    action: str
    comment: Optional[str] = None
    created_at: Optional[datetime] = None


class TransitionHistoryResponse(BaseModel):
    items: list[TransitionRecord]
    total: int
    page: int
    page_size: int


class WorkflowTaskResponse(BaseModel):
    """A task that needs either approval or material handling."""
    id: str
    task_type: str
    order_id: int
    inquiry_no: Optional[str] = None
    customer_name: str
    current_node_id: int
    stage_code: Optional[str] = None
    stage_name: str
    arrived_at: Optional[datetime] = None
    project_no_required: bool = False


class WorkflowTaskListResponse(BaseModel):
    items: list[WorkflowTaskResponse]

class OrderHistoryResponse(BaseModel):
    """Order transition history record."""
    id: int
    order_id: int
    from_node: Optional[int]
    to_node: Optional[int]
    from_stage_code: Optional[str] = None
    to_stage_code: Optional[str] = None
    action: str
    operator_id: Optional[int]
    operator_name: Optional[str] = None
    comment: Optional[str]
    created_at: Optional[datetime]

    model_config = {"from_attributes": True}
class ApprovalFlowApprover(BaseModel):
    id: int
    name: str


class ApprovalFlowRecord(BaseModel):
    id: int
    user_id: int
    user_name: str
    action: str
    comment: Optional[str] = None
    created_at: Optional[datetime] = None


class ApprovalFlowLevel(BaseModel):
    id: int
    level_order: int
    name: str
    approval_mode: str
    required_count: int
    approved_count: int
    status: str
    approvers: list[ApprovalFlowApprover]
    records: list[ApprovalFlowRecord]


class ApprovalFlowNode(BaseModel):
    node_id: int
    name: str
    status: str
    version: Optional[int] = None
    can_view_detail: bool = False
    detail_denied_reason: Optional[str] = None


class ApprovalFlowNodeDetailResponse(BaseModel):
    order_id: int
    node_id: int
    name: str
    status: str
    version: Optional[int] = None
    levels: list[ApprovalFlowLevel]
    rounds: list["ApprovalFlowRound"]


class ApprovalFlowRound(BaseModel):
    round_number: int
    started_at: Optional[datetime] = None
    levels: list[ApprovalFlowLevel]


class ApprovalFlowResponse(BaseModel):
    order_id: int
    status: str
    nodes: list[ApprovalFlowNode]
