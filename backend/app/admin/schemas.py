"""Admin API schemas."""
from pydantic import BaseModel
from typing import Optional


class AdminUserOut(BaseModel):
    id: int
    wecom_userid: str
    display_name: str
    role: str
    is_active: bool
    wecom_status: int
    approver_node_ids: list[int] = []

    class Config:
        from_attributes = True


class AdminUserUpdate(BaseModel):
    role: Optional[str] = None
    is_active: Optional[bool] = None
    approver_node_ids: Optional[list[int]] = None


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
