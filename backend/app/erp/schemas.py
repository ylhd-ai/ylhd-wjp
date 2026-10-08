"""Pydantic models for the ERP binding and sync API."""

from typing import Literal

from pydantic import BaseModel, Field


class ErpBindRequest(BaseModel):
    sales_order_fid: str = Field(min_length=1, max_length=64)
    sales_order_entry_id: str = Field(min_length=1, max_length=64)


class ErpCandidateOut(BaseModel):
    fid: str
    entry_id: str
    bill_no: str
    business_unit: str
    salesperson: str
    order_date: str
    customer_code: str
    customer_name: str | None
    customer_grade: str
    project_no: str
    specification: str
    product_name: str
    product_type: str | None
    material_code: str
    quantity: str
    shipped_quantity: str
    remaining_quantity: str
    delivery_date: str
    mrp_status: str
    document_status: str

class ErpAutoBindResult(BaseModel):
    mode: Literal["auto_bound", "multiple_matches", "no_keyword_match", "no_candidates"]
    candidates: list[ErpCandidateOut] = Field(default_factory=list)
    status: str | None = None
    detail: str | None = None


class ErpSupplyDocOut(BaseModel):
    id: int
    document_kind: str
    bill_no: str
    material_code: str | None
    material_name: str | None
    document_status_code: str | None
    creator_name: str | None
    requested_quantity: float | None
    quantity: float | None
    received_quantity: float | None
    expected_date: str | None
    business_status: str | None
    association_method: str
    eligible_for_auto_transition: bool
    parent_id: int | None


class ErpDetailOut(BaseModel):
    bound: bool
    sales_order_fid: str | None = None
    sales_order_entry_id: str | None = None
    sales_order_no: str | None = None
    order_date: str | None = None
    project_no: str | None = None
    specification: str | None = None
    product_type: str | None = None
    shipped_quantity: str | None = None
    remaining_quantity: str | None = None
    bound_by: int | None = None
    bound_at: str | None = None
    last_status_sync_at: str | None = None
    last_material_sync_at: str | None = None
    material_ready_at: str | None = None
    material_ready: bool = False
    next_sync_at: str | None = None
    document_status: str | None = None
    mrp_status: str | None = None
    customer_code: str | None = None
    customer_grade: str | None = None
    business_unit: str | None = None
    salesperson: str | None = None
    customer_name: str | None = None
    quantity: str | None = None
    material_code: str | None = None
    product_name: str | None = None
    delivery_date: str | None = None
    supply_documents: list[ErpSupplyDocOut] = []
    last_error: str | None = None


class ErpRefreshResult(BaseModel):
    status: str
    detail: str | None = None
