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
    department_id: int | None = None
    wecom_synced_at: datetime | None = None
    assigned_stage_codes: list[str] = []

    class Config:
        from_attributes = True


class AdminUserUpdate(BaseModel):
    role: Optional[str] = None
    can_create_orders: Optional[bool] = None
    department_id: Optional[int] = None


class HandoverGapOut(BaseModel):
    stage_code: str
    stage_name: str
    assignee_user_ids: list[int] = Field(default_factory=list)
    inactive_assignees: list[str] = Field(default_factory=list)


class HandoverUpdate(BaseModel):
    replacement_user_id: int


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
# Node-level workflow administration
# ============================================================

class WorkflowStageRuleIn(BaseModel):
    """The editable policy for one fixed stage, saved independently."""

    stage_code: str
    enabled: bool = True
    completion_modes: list[str] = Field(default_factory=lambda: ["manual"])
    file_policy: str = "none"
    requires_project_no: bool = False
    assignee_user_ids: list[int] = Field(default_factory=list)
    complete_target_stage_codes: list[str] = Field(default_factory=list)
    reject_target_stage_codes: list[str] = Field(default_factory=list)
    special_target_stage_codes: dict[str, list[str]] = Field(default_factory=dict)


class WorkflowStageRuleOut(WorkflowStageRuleIn):
    stage_name: str
    parent_node_id: int
    updated_by_name: str = "系统初始化"
    updated_at: datetime | None = None

class ErpConfigOut(BaseModel):
    """Read-only ERP integration status; secrets never leave environment variables."""
    erp_enabled: bool
    status_sync_interval_minutes: int
    material_sync_interval_minutes: int
    material_sync_scan_seconds: int
    kingdee_configured: bool
    kingdee_base_url: str = ""
    hint: str


class StageSlaRuleUpdate(BaseModel):
    limit_minutes: int = Field(ge=1, le=525600)
    calendar_mode: str = "natural"
    first_remind_minutes: int | None = Field(default=None, ge=0, le=525600)
    overdue_repeat_minutes: int | None = Field(default=None, ge=1, le=525600)
    recipient_types: list[str] = Field(default_factory=list)
    department_id: int | None = None
    calendar_id: int | None = None
    second_escalation_enabled: bool = False
    second_escalation_delay_minutes: int = Field(default=60, ge=1, le=525600)
    second_recipient_mode: str = "wecom_leader"
    second_manual_recipient_user_ids: list[int] = Field(default_factory=list)
    third_escalation_enabled: bool = False
    third_escalation_delay_minutes: int = Field(default=120, ge=1, le=525600)
    third_recipient_mode: str = "wecom_leader"
    third_manual_recipient_user_ids: list[int] = Field(default_factory=list)


class StageSlaRuleOut(StageSlaRuleUpdate):
    stage_code: str
    stage_name: str
    parent_node_id: int
    department_id: int | None = None
    calendar_id: int | None = None
    updated_by_name: str = "系统初始化"
    updated_at: datetime | None = None


class ReminderEscalationSettingsUpdate(BaseModel):
    second_delay_minutes: int = Field(ge=1, le=525600)
    third_delay_minutes: int = Field(ge=1, le=525600)


class ReminderEscalationSettingsOut(ReminderEscalationSettingsUpdate):
    updated_by_name: str = "系统初始化"
    updated_at: datetime | None = None


class ReminderLogOut(BaseModel):
    id: int
    order_id: int
    inquiry_no: str | None = None
    project_no: str | None = None
    phase_name: str
    stage_code: str
    stage_name: str
    reminder_type: str
    assignees: list[str] = Field(default_factory=list)
    deadline_at: datetime
    trigger_at: datetime
    completed_at: datetime | None = None
    current_status: str = "处理中"
    recipients: list[str] = Field(default_factory=list)
    recipient_count: int
    escalation_level: int = 1
    recipient_source: str | None = None
    skip_reason: str | None = None
    outbox_id: int | None = None
    outbox_status: str | None = None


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
    callback_configured: bool = False
    last_event_at: datetime | None = None
    last_full_sync_at: datetime | None = None
    pending_events: int = 0
    failed_events: int = 0
    pending_handovers: int = 0
