"""Admin API schemas."""
from datetime import datetime

from pydantic import BaseModel, Field
from typing import Optional


# ============================================================
# Multi-level approval schemas (Phase 2)
# ============================================================

class LevelApproverRef(BaseModel):
    """Lightweight reference to a level approver."""
    id: int
    user_id: int
    user_name: str = ""


class NodeLevelOut(BaseModel):
    """A single approval level with its approvers (a specific version)."""
    id: int
    node_id: int
    level_order: int
    version: int = 1
    name: str
    approval_mode: str
    required_count: int
    approvers: list[LevelApproverRef] = []

    model_config = {"from_attributes": True}


class NodeLevelIn(BaseModel):
    """Body for creating a new level (appended to the end)."""
    node_id: int
    name: str = ""
    approval_mode: str = "parallel"  # sequential | parallel
    required_count: int = 1
    approver_user_ids: list[int]


class NodeLevelEditIn(BaseModel):
    """Body for editing a level -> creates a new version.

    All fields are optional. If not provided, the current version's value
    is used. approver_user_ids fully replaces the approver list at the
    new version.
    """
    name: Optional[str] = None
    approval_mode: Optional[str] = None  # sequential | parallel
    required_count: Optional[int] = None
    approver_user_ids: list[int] = []


class LevelRevertIn(BaseModel):
    """Body for reverting a level to a previous version's content."""
    from_version: int


class NodeRevertIn(BaseModel):
    """Body for reverting an entire node to a previous publish version.
    Copies the level configuration that existed at from_version into a new
    publish (max+1). Other levels not present at from_version keep their
    current content.
    """
    from_version: int


class NodeEditLevelIn(BaseModel):
    """One level entry inside a node-level edit batch.

    `level_id` identifies which existing level this entry refers to:
      - level_id == 0: create a new level (level_order must not already exist)
      - level_id > 0: update that level to a new version (with the fields below)
    """
    level_id: int = 0
    level_order: int
    name: str = ""
    approval_mode: str = "parallel"  # sequential | parallel
    required_count: int = 1
    approver_user_ids: list[int] = []


class NodeEditIn(BaseModel):
    """Body for editing an entire node as one atomic transaction.

    The full set of desired active levels for the node. Levels present in
    the current latest version but missing here are soft-deleted (their
    row is preserved for audit). Levels appearing here are either
    created (level_id=0) or updated to a new version (level_id>0).
    """
    levels: list[NodeEditLevelIn]


class LevelApproverAdd(BaseModel):
    """Body for adding multiple approvers to a level."""
    user_ids: list[int]


class LevelReorderIn(BaseModel):
    """Body for reordering a level within a node."""
    level_id: int
    new_level_order: int


class NodeTreeNodeOut(BaseModel):
    """One node entry in the node-tree response."""
    node_id: int
    levels: list[NodeLevelOut] = []        # latest versions only by default
    history: list[NodeLevelOut] = []       # older versions, when ?include_history=true


class NodeTreeOut(BaseModel):
    """Full node tree (6 nodes) with their level config."""
    nodes: list[NodeTreeNodeOut]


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
    approver_node_ids: list[int] = []
    assigned_stage_codes: list[str] = []

    class Config:
        from_attributes = True


class AdminUserUpdate(BaseModel):
    role: Optional[str] = None
    is_active: Optional[bool] = None
    can_create_orders: Optional[bool] = None
    approver_node_ids: Optional[list[int]] = None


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


class NodeApproverOut(BaseModel):
    id: int
    node_id: int
    user_id: int
    user_name: str
    approval_mode: str

    class Config:
        from_attributes = True


class NodeApproverIn(BaseModel):
    node_id: int
    user_id: int
    approval_mode: str = "any"


class NodeApproverUpdate(BaseModel):
    approval_mode: str


# ============================================================
# Versioned workflow administration (no approval or ERP execution)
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
