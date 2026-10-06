"""Persistent technical runtime configuration models."""

from sqlalchemy import Boolean, Column, DateTime, Integer
from sqlalchemy.sql import func

from app.db.session import Base


class ErpRuntimeConfig(Base):
    __tablename__ = "erp_runtime_config"

    id = Column(Integer, primary_key=True, autoincrement=False)
    erp_enabled = Column(Boolean, nullable=False, default=False)
    status_sync_interval_minutes = Column(Integer, nullable=False, default=2)
    material_sync_interval_minutes = Column(Integer, nullable=False, default=15)
    material_sync_scan_seconds = Column(Integer, nullable=False, default=30)
    mes_enabled = Column(Boolean, nullable=False, default=False)
    mes_sync_interval_minutes = Column(Integer, nullable=False, default=5)
    updated_by = Column(Integer, nullable=True, index=True)
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())
