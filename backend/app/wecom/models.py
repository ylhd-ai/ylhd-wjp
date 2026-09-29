"""Persistence for Enterprise WeChat callback processing."""
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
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


class WeComUserLeaderRelation(Base):
    __tablename__ = "wecom_user_leader_relations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    employee_user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    leader_wecom_userid = Column(String(64), nullable=False)
    leader_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    is_active = Column(Boolean, nullable=False, default=True)
    synced_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, nullable=False, server_default=func.now())

    __table_args__ = (
        UniqueConstraint("employee_user_id", "leader_wecom_userid", name="uq_wecom_employee_leader"),
    )
