"""Pydantic schemas for personal task APIs."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


Priority = Literal["low", "normal", "high"]


class ManualTaskCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    note: str | None = Field(default=None, max_length=4000)
    due_at: datetime | None = None
    priority: Priority = "normal"


class ManualTaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    note: str | None = Field(default=None, max_length=4000)
    due_at: datetime | None = None
    priority: Priority | None = None


class PersonalTaskItem(BaseModel):
    id: int | str
    task_type: Literal["system", "manual"]
    title: str
    note: str | None = None
    due_at: datetime | None = None
    priority: str
    status: Literal["pending", "completed"]
    order_id: int | None = None
    inquiry_no: str | None = None
    project_no: str | None = None
    customer_name: str | None = None
    stage_name: str | None = None
    can_edit: bool = False
    can_delete: bool = False
    can_complete: bool = False


class PersonalTaskSummary(BaseModel):
    total: int
    pending: int
    today: int
    completed: int


class PersonalTaskListResponse(BaseModel):
    items: list[PersonalTaskItem]
    summary: PersonalTaskSummary


class ManualTaskResponse(PersonalTaskItem):
    pass
