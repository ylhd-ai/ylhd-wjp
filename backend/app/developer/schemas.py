"""Developer administrator API schemas."""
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
    kingdee_configured: bool
    kingdee_base_url: str = ""
    hint: str


class DeveloperWeComStatusOut(BaseModel):
    integration_state: str
    trusted_domain_required: bool
    https_required: bool
    callback_path: str