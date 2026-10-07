"""Normalized DTOs for the read-only MES endpoints."""
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class MesWorkorder(BaseModel):
    workorder_no: str
    woid: str | None = None
    mtid: str | None = None
    route_id: str | None = None
    status_code: str | None = None
    status_label: str | None = None
    material_code: str | None = None
    material_name: str | None = None
    plan_qty: float | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None
    raw: dict[str, Any] = Field(default_factory=dict)


class MesRouteStep(BaseModel):
    procedure_order: int
    procedure_name: str
    raw: dict[str, Any] = Field(default_factory=dict)


class MesRoute(BaseModel):
    mtid: str
    route_id: str | None = None
    steps: list[MesRouteStep] = Field(default_factory=list)
    raw: Any = None


class MesProgress(BaseModel):
    workorder_no: str
    wopid: str
    procedure_order: int | None = None
    procedure_name: str | None = None
    plan_qty: float | None = None
    arranged_qty: float | None = None
    completed_qty: float | None = None
    pending_qty: float | None = None
    raw: dict[str, Any] = Field(default_factory=dict)


class MesProgressPage(BaseModel):
    items: list[MesProgress] = Field(default_factory=list)
    page_num: int = 1
    page_size: int = 500
    has_more: bool = False


class MesProcedureOut(BaseModel):
    order: int
    name: str
    status: str
    plan_qty: float | None = None
    completed_qty: float | None = None
    arranged_qty: float | None = None


class MesDetailOut(BaseModel):
    matched: bool
    status: str | None = None
    status_code: str | None = None
    workorder_no: str | None = None
    material_code: str | None = None
    material_name: str | None = None
    plan_qty: float | None = None
    completed_qty: float | None = None
    progress_pct: float | None = None
    procedures: list[MesProcedureOut] = Field(default_factory=list)
    synced_at: datetime | None = None
    message: str = "暂无数据"


class MesDetailsOut(BaseModel):
    items: list[MesDetailOut] = Field(default_factory=list)
