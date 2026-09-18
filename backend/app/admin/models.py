"""Admin configuration audit trail."""
from sqlalchemy import Column, DateTime, Integer, String, Text
from sqlalchemy.sql import func

from app.db.session import Base


class AdminAuditLog(Base):
    __tablename__ = "admin_audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    admin_id = Column(Integer, nullable=False, index=True)
    admin_name = Column(String(128), nullable=False, default="")
    action = Column(String(64), nullable=False, index=True)
    target = Column(String(128), nullable=False)
    detail_json = Column(Text, nullable=False, default="{}")
    created_at = Column(DateTime, nullable=False, server_default=func.now())
