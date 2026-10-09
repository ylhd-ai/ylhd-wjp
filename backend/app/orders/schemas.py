"""Pydantic schemas for Order API requests and responses."""
from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field


class OrderCreate(BaseModel):
    """Request body for creating a new order."""
    customer_name: str = Field(..., min_length=1, max_length=128)
    product_desc: Optional[str] = None
    amount: float = Field(default=0.0, ge=0)
    delivery_date: Optional[datetime] = None


class OrderBasicInfoUpdate(BaseModel):
    """Request body for updating editable order summary fields."""
    customer_name: str = Field(..., min_length=1, max_length=128)
    customer_level: Optional[str] = Field(default=None, max_length=64)
    quantity: Optional[float] = Field(default=None, ge=0)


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
    customer_level: Optional[str] = None
    project_no: Optional[str] = None
    product_desc: Optional[str] = None
    quantity: Optional[float] = None
    amount: float
    delivery_date: Optional[datetime] = None
    current_node_id: int
    current_stage_code: Optional[str] = None
    status: str
    version: int
    created_by: Optional[int] = None
    creator_name: Optional[str] = None
    current_handler_id: Optional[int] = None
    current_handler_name: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    can_operate_order: bool = False
    can_download_files: bool = False
    can_edit_files: bool = False
    can_complete_stage: bool = False
    can_reject_stage: bool = False
    can_upload_files: bool = False
    can_edit_basic_info: bool = False
    completion_target_stage_codes: list[str] = []
    reject_target_stage_codes: list[str] = []
    special_target_stage_codes: dict[str, list[str]] = {}
    stage_completion_modes: dict[str, list[str]] = {}

    model_config = {"from_attributes": True}


class OrderListResponse(BaseModel):
    """Paginated order list."""
    items: list[OrderResponse]
    total: int
    page: int
    page_size: int


class OrderFilterHandler(BaseModel):
    id: int
    name: str


class OrderFilterOptionsResponse(BaseModel):
    handlers: list[OrderFilterHandler]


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


class TransitionHistoryRecord(BaseModel):
    """A workflow operation record across all orders."""
    id: int
    order_id: int
    phase_id: Optional[int] = None
    phase_name: Optional[str] = None
    project_no: Optional[str] = None
    inquiry_no: Optional[str] = None
    customer_name: str
    from_node: Optional[int] = None
    to_node: Optional[int] = None
    from_node_label: Optional[str] = None
    to_node_label: Optional[str] = None
    stage_name: str
    from_stage_label: Optional[str] = None
    to_stage_label: Optional[str] = None
    action: str
    action_label: str
    operator_name: Optional[str] = None
    comment: Optional[str] = None
    created_at: Optional[datetime] = None


class TransitionHistoryPageResponse(BaseModel):
    items: list[TransitionHistoryRecord]
    total: int
    page: int
    page_size: int


class WorkflowTaskResponse(BaseModel):
    """A task that requires current-stage handling."""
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


class HistoryViewStage(BaseModel):
    code: str
    label: str
    state: str
    entered_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class HistoryViewFile(BaseModel):
    id: int
    stage_code: Optional[str] = None
    stage_name: Optional[str] = None
    original_name: str
    relative_path: str
    current_version: int = 0
    version_id: Optional[int] = None
    size_bytes: int = 0
    can_download: bool = True
    is_excel: bool = False


class OrderHistoryViewResponse(BaseModel):
    content_type: Literal["history", "inquiry_files", "erp", "mes"]
    stage: HistoryViewStage
    history: list[OrderHistoryResponse]
    erp: object | None = None
    mes: list[object] = []
    files: list[HistoryViewFile] = []
