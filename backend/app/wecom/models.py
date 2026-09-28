"""Persistence for Enterprise WeChat callback processing."""
from sqlalchemy import Column, DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.sql import func

from app.db.session import Base


class WeComEventLog(Base):
    __tablename__ = "wecom_event_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    event_id = Column(String(128), nullable=False)
    event_type = Column(String(64), nullable=False)
    userid = Column(String(64), nullable=True, index=True)
    status = Column(String(16), nullable=False, default="received")
    payload_json = Column(Text, nullable=False, default="{}")
    error_message = Column(Text, nullable=True)
    received_at = Column(DateTime, nullable=False, server_default=func.now())
    processed_at = Column(DateTime, nullable=True)

    __table_args__ = (UniqueConstraint("event_id", name="uq_wecom_event_log_event_id"),)
