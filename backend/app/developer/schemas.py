"""Developer administrator API schemas."""
from datetime import datetime

from pydantic import BaseModel, Field


class DeveloperUserOut(BaseModel):
    id: int
    wecom_userid: str
    display_name: str
    is_active: bool
    wecom_status: int
    business_authorized: bool

    model_config = {"from_attributes": True}


class DeveloperUserCreate(BaseModel):
    wecom_userid: str = Field(min_length=1, max_length=64)
    display_name: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=6, max_length=128)


class DeveloperUserStatusUpdate(BaseModel):
    is_active: bool


class DeveloperPasswordReset(BaseModel):
    password: str = Field(min_length=6, max_length=128)


class DeveloperErpConfigOut(BaseModel):
    erp_enabled: bool
    status_sync_interval_minutes: int
    material_sync_interval_minutes: int
    material_sync_scan_seconds: int
    mes_enabled: bool
    mes_sync_interval_minutes: int
    kingdee_configured: bool
    kingdee_base_url: str = ""
    hint: str


class DeveloperErpConfigUpdate(BaseModel):
    erp_enabled: bool = False
    status_sync_interval_minutes: int = Field(ge=1, le=1440)
    material_sync_interval_minutes: int = Field(ge=1, le=10080)
    material_sync_scan_seconds: int = Field(ge=5, le=3600)
    mes_enabled: bool | None = None
    mes_sync_interval_minutes: int | None = Field(default=None, ge=1, le=1440)


class DeveloperMesConfigOut(BaseModel):
    mes_enabled: bool
    mes_sync_interval_minutes: int
    mes_base_url: str = ""
    mes_configured: bool = False
    hint: str


class DeveloperMesConfigUpdate(BaseModel):
    mes_enabled: bool = False
    mes_sync_interval_minutes: int = Field(ge=1, le=1440)


class DeveloperWeComStatusOut(BaseModel):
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
