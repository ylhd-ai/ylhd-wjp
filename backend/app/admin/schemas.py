"""Admin API schemas."""
from datetime import datetime

from pydantic import BaseModel, Field
from typing import Optional


# ============================================================
# ============================================================

class StageAssigneeOut(BaseModel):
    stage_code: str
    stage_name: str
    user_ids: list[int]


class StageAssigneeUpdate(BaseModel):
    user_ids: list[int] = []


class AdminUserOut(BaseModel):
    id: int
    wecom_userid: str
    display_name: str
    role: str
    is_active: bool
    wecom_status: int
    can_create_orders: bool = False
    assigned_stage_codes: list[str] = []

    class Config:
        from_attributes = True


class AdminUserUpdate(BaseModel):
    role: Optional[str] = None
    is_active: Optional[bool] = None
    can_create_orders: Optional[bool] = None


class AdminUserPasswordReset(BaseModel):
    password: str = Field(min_length=6, max_length=128)


class NodeTransitionOut(BaseModel):
    id: int
    from_node: int
    to_node: int

    class Config:
        from_attributes = True


class NodeTransitionIn(BaseModel):
    from_node: int
    to_node: int


# ============================================================
# Versioned workflow administration (no ERP execution)
# ============================================================

class WorkflowStageRuleIn(BaseModel):
    """The editable policy for one fixed stage in the global draft."""

    stage_code: str
    enabled: bool = True
    completion_modes: list[str] = Field(default_factory=lambda: ["manual"])
    file_policy: str = "none"
    requires_project_no: bool = False
    assignee_user_ids: list[int] = Field(default_factory=list)
    complete_target_stage_codes: list[str] = Field(default_factory=list)
    reject_target_stage_codes: list[str] = Field(default_factory=list)
    special_target_stage_codes: dict[str, list[str]] = Field(default_factory=dict)
    reminder_recipients: list[str] = Field(default_factory=list)


class WorkflowStageRuleOut(WorkflowStageRuleIn):
    stage_name: str
    parent_node_id: int


class WorkflowVersionOut(BaseModel):
    id: int
    version_no: int
    status: str
    created_by: int
    published_by: int | None = None
    created_at: datetime | None = None
    published_at: datetime | None = None
    warnings: list[str] = Field(default_factory=list)


class WorkflowVersionDetailOut(WorkflowVersionOut):
    rules: list[WorkflowStageRuleOut] = Field(default_factory=list)


class ErpConfigOut(BaseModel):
    """Read-only ERP integration status; secrets never leave environment variables."""
    erp_enabled: bool
    status_sync_interval_minutes: int
    material_sync_interval_minutes: int
    material_sync_scan_seconds: int
    kingdee_configured: bool
    kingdee_base_url: str = ""
    hint: str


class WorkflowDraftRulesUpdate(BaseModel):
    rules: list[WorkflowStageRuleIn]


class StageSlaRuleUpdate(BaseModel):
    limit_minutes: int = Field(ge=1, le=525600)
    calendar_mode: str = "natural"
    first_remind_minutes: int | None = Field(default=None, ge=0, le=525600)
    overdue_repeat_minutes: int | None = Field(default=None, ge=1, le=525600)
    recipient_types: list[str] = Field(default_factory=list)


class StageSlaRuleOut(StageSlaRuleUpdate):
    stage_code: str
    stage_name: str


class ReminderLogOut(BaseModel):
    id: int
    order_id: int
    inquiry_no: str | None = None
    stage_code: str
    stage_name: str
    reminder_type: str
    trigger_at: datetime
    recipients: list[str] = Field(default_factory=list)
    recipient_count: int
    outbox_id: int | None = None
    outbox_status: str | None = None
    created_at: datetime | None = None


class ReminderLogPageOut(BaseModel):
    items: list[ReminderLogOut] = Field(default_factory=list)
    total: int
    page: int
    page_size: int


class WeComIntegrationStatusOut(BaseModel):
    integration_state: str
    trusted_domain_required: bool
    https_required: bool
    callback_path: str
