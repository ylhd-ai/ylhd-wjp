"""Persistent models for company and department working calendars."""

from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.sql import func

from app.db.session import Base


class WorkCalendar(Base):
    __tablename__ = "work_calendars"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(64), nullable=False, unique=True, index=True)
    name = Column(String(128), nullable=False)
    schedule_type = Column(String(32), nullable=False, default="weekly")
    timezone = Column(String(64), nullable=False, default="Asia/Shanghai")
    anchor_date = Column(Date, nullable=True)
    anchor_is_big_week = Column(Boolean, nullable=True)
    weekly_periods_json = Column(Text, nullable=False, default="{}")
    version = Column(Integer, nullable=False, default=1)
    is_default = Column(Boolean, nullable=False, default=False)
    is_active = Column(Boolean, nullable=False, default=True)
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())


class WorkCalendarException(Base):
    __tablename__ = "work_calendar_exceptions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    calendar_id = Column(Integer, ForeignKey("work_calendars.id", ondelete="CASCADE"), nullable=False, index=True)
    exception_date = Column(Date, nullable=False)
    range_start_date = Column(Date, nullable=True)
    range_end_date = Column(Date, nullable=True)
    exception_type = Column(String(32), nullable=False)
    periods_json = Column(Text, nullable=False, default="[]")
    source = Column(String(16), nullable=False, default="manual")
    import_batch_id = Column(Integer, ForeignKey("work_calendar_import_batches.id"), nullable=True)
    description = Column(String(255), nullable=False, default="")
    is_active = Column(Boolean, nullable=False, default=True)
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (UniqueConstraint("calendar_id", "exception_date", name="uq_work_calendar_exception_date"),)


class WorkCalendarImportBatch(Base):
    __tablename__ = "work_calendar_import_batches"

    id = Column(Integer, primary_key=True, autoincrement=True)
    calendar_id = Column(Integer, ForeignKey("work_calendars.id", ondelete="CASCADE"), nullable=False, index=True)
    file_name = Column(String(255), nullable=False)
    status = Column(String(16), nullable=False, default="preview")
    error_count = Column(Integer, nullable=False, default=0)
    imported_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())


class StageSlaSnapshot(Base):
    __tablename__ = "stage_sla_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    stage_code = Column(String(64), nullable=False)
    entered_at = Column(DateTime, nullable=False)
    limit_minutes = Column(Integer, nullable=False)
    calendar_mode = Column(String(16), nullable=False)
    calendar_id = Column(Integer, nullable=True)
    calendar_version = Column(Integer, nullable=True)
    deadline_at = Column(DateTime, nullable=False)
    first_remind_at = Column(DateTime, nullable=True)
    overdue_repeat_minutes = Column(Integer, nullable=True)
    recipient_types_json = Column(Text, nullable=False, default="[]")
    second_escalation_enabled = Column(Boolean, nullable=False, default=False)
    second_escalation_delay_minutes = Column(Integer, nullable=False, default=60)
    second_recipient_mode = Column(String(16), nullable=False, default="wecom_leader")
    second_manual_recipient_user_ids_json = Column(Text, nullable=False, default="[]")
    third_escalation_enabled = Column(Boolean, nullable=False, default=False)
    third_escalation_delay_minutes = Column(Integer, nullable=False, default=120)
    third_recipient_mode = Column(String(16), nullable=False, default="wecom_leader")
    third_manual_recipient_user_ids_json = Column(Text, nullable=False, default="[]")
    created_at = Column(DateTime, nullable=False, server_default=func.now())

    __table_args__ = (UniqueConstraint("order_id", "stage_code", "entered_at", name="uq_stage_sla_snapshot"),)
