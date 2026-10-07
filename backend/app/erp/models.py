"""Persistence models for read-only ERP order and material synchronization."""

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.sql import func

from app.db.session import Base


class ErpOrderBinding(Base):
    """The single confirmed Kingdee sales-order entry bound to one local order."""

    __tablename__ = "erp_order_bindings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    sales_order_fid = Column(String(64), nullable=False)
    sales_order_entry_id = Column(String(64), nullable=False)
    sales_order_no = Column(String(64), nullable=True)
    bound_by = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    bound_at = Column(DateTime, nullable=False, server_default=func.now())
    next_sync_at = Column(DateTime, nullable=True, index=True)
    sync_lock_until = Column(DateTime, nullable=True, index=True)
    last_status_sync_at = Column(DateTime, nullable=True)
    last_material_sync_at = Column(DateTime, nullable=True)
    material_ready_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint("sales_order_fid", "sales_order_entry_id", name="uq_erp_order_binding_sales_entry"),
    )


class ErpOrderSnapshot(Base):
    """Read-only snapshot of the selected sales-order entry at a sync point."""

    __tablename__ = "erp_order_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    binding_id = Column(Integer, ForeignKey("erp_order_bindings.id", ondelete="CASCADE"), nullable=False, index=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    document_status_code = Column(String(32), nullable=True)
    mrp_status_code = Column(String(32), nullable=True)
    payload_json = Column(Text, nullable=False)
    fetched_at = Column(DateTime, nullable=False, server_default=func.now(), index=True)


class ErpPlanOrderSnapshot(Base):
    """Read-only plan-order data found for the selected ERP sales-order entry."""

    __tablename__ = "erp_plan_order_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    binding_id = Column(Integer, ForeignKey("erp_order_bindings.id", ondelete="CASCADE"), nullable=False, index=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    external_document_id = Column(String(64), nullable=False)
    external_entry_id = Column(String(64), nullable=False, default="")
    bill_no = Column(String(64), nullable=False)
    sales_order_entry_id = Column(String(64), nullable=True)
    sales_order_no = Column(String(64), nullable=True)
    project_no = Column(String(64), nullable=True)
    material_code = Column(String(128), nullable=True)
    quantity = Column(Numeric(18, 4), nullable=True)
    data_source_code = Column(String(32), nullable=True)
    document_status_code = Column(String(32), nullable=True)
    association_method = Column(String(64), nullable=False, default="unverified")
    association_verified = Column(Boolean, nullable=False, default=False)
    payload_json = Column(Text, nullable=False)
    fetched_at = Column(DateTime, nullable=False, server_default=func.now(), index=True)

    __table_args__ = (
        UniqueConstraint("binding_id", "external_document_id", "external_entry_id", name="uq_erp_plan_snapshot_source"),
    )


class ErpSupplyDocumentSnapshot(Base):
    """Read-only procurement, outsource, and production material-document snapshot."""

    __tablename__ = "erp_supply_document_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    binding_id = Column(Integer, ForeignKey("erp_order_bindings.id", ondelete="CASCADE"), nullable=False, index=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    parent_id = Column(Integer, ForeignKey("erp_supply_document_snapshots.id", ondelete="SET NULL"), nullable=True, index=True)
    document_kind = Column(String(32), nullable=False, index=True)
    external_document_id = Column(String(64), nullable=False)
    external_entry_id = Column(String(64), nullable=False, default="")
    bill_no = Column(String(64), nullable=False)
    document_status_code = Column(String(32), nullable=True)
    document_status_name = Column(String(128), nullable=True)
    creator_name = Column(String(128), nullable=True)
    creator_field_verified = Column(Boolean, nullable=False, default=False)
    material_code = Column(String(128), nullable=True)
    material_name = Column(String(255), nullable=True)
    project_no = Column(String(64), nullable=True)
    requested_quantity = Column(Numeric(18, 4), nullable=True)
    quantity = Column(Numeric(18, 4), nullable=True)
    received_quantity = Column(Numeric(18, 4), nullable=True)
    expected_date = Column(DateTime, nullable=True)
    business_status = Column(String(32), nullable=True)
    association_method = Column(String(64), nullable=False, default="unverified")
    association_verified = Column(Boolean, nullable=False, default=False)
    eligible_for_auto_transition = Column(Boolean, nullable=False, default=False)
    payload_json = Column(Text, nullable=False, default="{}")
    fetched_at = Column(DateTime, nullable=False, server_default=func.now(), index=True)

    __table_args__ = (
        UniqueConstraint("binding_id", "external_document_id", "external_entry_id", name="uq_erp_supply_snapshot_source"),
    )


class ErpSyncRun(Base):
    """Auditable result of a triggered or scheduled ERP read-only synchronization."""

    __tablename__ = "erp_sync_runs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    binding_id = Column(Integer, ForeignKey("erp_order_bindings.id", ondelete="CASCADE"), nullable=False, index=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    trigger = Column(String(32), nullable=False)
    sync_kind = Column(String(32), nullable=False)
    status = Column(String(16), nullable=False, default="running", index=True)
    error_message = Column(Text, nullable=True)
    attempt_count = Column(Integer, nullable=False, default=0)
    started_at = Column(DateTime, nullable=False, server_default=func.now(), index=True)
    completed_at = Column(DateTime, nullable=True)
