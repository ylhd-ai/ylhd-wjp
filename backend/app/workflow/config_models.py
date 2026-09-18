"""Versioned workflow rules and independently managed reminder policies."""
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.sql import func

from app.db.session import Base


class WorkflowConfigVersion(Base):
    __tablename__ = "workflow_config_versions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    version_no = Column(Integer, nullable=False, unique=True)
    status = Column(String(16), nullable=False)  # draft | published | archived
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    published_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    published_at = Column(DateTime, nullable=True)


class WorkflowStageRule(Base):
    __tablename__ = "workflow_stage_rules"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workflow_version_id = Column(Integer, ForeignKey("workflow_config_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    stage_code = Column(String(64), nullable=False)
    enabled = Column(Boolean, nullable=False, default=True)
    completion_modes = Column(String(64), nullable=False, default="manual")
    file_policy = Column(String(16), nullable=False, default="none")
    requires_project_no = Column(Boolean, nullable=False, default=False)
    complete_targets_json = Column(Text, nullable=False, default="[]")
    reject_targets_json = Column(Text, nullable=False, default="[]")
    special_targets_json = Column(Text, nullable=False, default="{}")
    reminder_recipients_json = Column(Text, nullable=False, default="[]")
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (UniqueConstraint("workflow_version_id", "stage_code", name="uq_workflow_version_stage_rule"),)


class WorkflowStageRuleAssignee(Base):
    __tablename__ = "workflow_stage_rule_assignees"

    id = Column(Integer, primary_key=True, autoincrement=True)
    stage_rule_id = Column(Integer, ForeignKey("workflow_stage_rules.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())

    __table_args__ = (UniqueConstraint("stage_rule_id", "user_id", name="uq_workflow_stage_rule_assignee"),)


class StageSlaRule(Base):
    __tablename__ = "stage_sla_rules"

    stage_code = Column(String(64), primary_key=True)
    limit_minutes = Column(Integer, nullable=False)
    calendar_mode = Column(String(16), nullable=False, default="natural")
    first_remind_minutes = Column(Integer, nullable=True)
    overdue_repeat_minutes = Column(Integer, nullable=True)
    recipient_types_json = Column(Text, nullable=False, default="[]")
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())


class StageReminderLog(Base):
    __tablename__ = "stage_reminder_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    stage_code = Column(String(64), nullable=False)
    reminder_type = Column(String(32), nullable=False)
    trigger_at = Column(DateTime, nullable=False)
    recipients_json = Column(Text, nullable=False)
    outbox_id = Column(Integer, ForeignKey("notification_outbox.id"), nullable=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())

    __table_args__ = (
        UniqueConstraint("order_id", "stage_code", "reminder_type", "trigger_at", name="uq_stage_reminder_delivery"),
    )
