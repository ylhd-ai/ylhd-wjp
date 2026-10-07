"""Local, read-only snapshots of MES production data."""

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.sql import func

from app.db.session import Base


class MesOrderBinding(Base):
    __tablename__ = "mes_order_bindings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    workorder_no = Column(String(128), nullable=False, index=True)
    woid = Column(String(64), nullable=True, index=True)
    mtid = Column(String(64), nullable=True, index=True)
    route_id = Column(String(64), nullable=True, index=True)
    mes_status_code = Column(String(16), nullable=True, index=True)
    mes_status = Column(String(32), nullable=True, index=True)
    material_code = Column(String(128), nullable=True, index=True)
    material_name = Column(String(255), nullable=True)
    plan_qty = Column(Float, nullable=True)
    mes_start_at = Column(DateTime, nullable=True)
    mes_end_at = Column(DateTime, nullable=True)
    match_status = Column(String(16), nullable=False, default="matched", index=True)
    error_message = Column(Text, nullable=True)
    last_matched_at = Column(DateTime, nullable=True)
    last_route_sync_at = Column(DateTime, nullable=True)
    last_progress_sync_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (UniqueConstraint("order_id", "workorder_no", name="uq_mes_order_binding_order_workorder"),)


class MesRouteSnapshot(Base):
    __tablename__ = "mes_route_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    binding_id = Column(Integer, ForeignKey("mes_order_bindings.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    mtid = Column(String(64), nullable=False, index=True)
    route_json = Column(Text, nullable=False, default="[]")
    source_route_id = Column(String(64), nullable=True)
    fetched_at = Column(DateTime, nullable=False, server_default=func.now(), index=True)


class MesProcedureSnapshot(Base):
    __tablename__ = "mes_procedure_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    binding_id = Column(Integer, ForeignKey("mes_order_bindings.id", ondelete="CASCADE"), nullable=False, index=True)
    wopid = Column(String(64), nullable=False)
    workorder_no = Column(String(128), nullable=False, index=True)
    procedure_order = Column(Integer, nullable=True, index=True)
    procedure_name = Column(String(255), nullable=True)
    plan_qty = Column(Float, nullable=True)
    arranged_qty = Column(Float, nullable=True)
    completed_qty = Column(Float, nullable=True)
    pending_qty = Column(Float, nullable=True)
    status = Column(String(16), nullable=False, default="pending", index=True)
    payload_json = Column(Text, nullable=False, default="{}")
    fetched_at = Column(DateTime, nullable=False, server_default=func.now(), index=True)

    __table_args__ = (UniqueConstraint("binding_id", "wopid", name="uq_mes_procedure_binding_wopid"),)
