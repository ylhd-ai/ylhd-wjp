"""Typed records returned by the read-only Kingdee client."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SalesOrderCandidate:
    """A sales-order entry that can be bound to a local order."""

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


@dataclass(frozen=True, slots=True)
class PlanOrderRecord:
    """A plan-order entry associated with a selected sales-order entry."""

    fid: str
    bill_no: str
    sales_entry_id: str
    sales_order_no: str
    project_no: str
    material_code: str
    quantity: str
    data_source: str
    document_status: str
    association_method: str
    entry_id: str | None = None
    association_verified: bool = False


@dataclass(frozen=True, slots=True)
class SupplyDocumentRecord:
    """A procurement, outsource, or production document entry."""

    document_type: str
    fid: str
    bill_no: str
    created_at: str
    document_status: str
    creator: str | None
    creator_field_verified: bool
    material_code: str
    material_name: str
    project_no: str
    requested_quantity: str | None
    quantity: str | None
    received_quantity: str | None
    expected_date: str | None
    association_method: str
    business_status: str | None = None
    entry_id: str | None = None
    parent_document_id: str | None = None
    parent_entry_id: str | None = None
    association_verified: bool = False
    eligible_for_auto_transition: bool = False