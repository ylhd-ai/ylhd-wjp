"""Node-level workflow rules and independently managed reminder policies."""
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.sql import func

from app.db.session import Base
from app.workflow.calendar_models import WorkCalendar


class WorkflowStageRule(Base):
    __tablename__ = "workflow_stage_rules"

    id = Column(Integer, primary_key=True, autoincrement=True)
    stage_code = Column(String(64), nullable=False, unique=True)
    enabled = Column(Boolean, nullable=False, default=True)
    completion_modes = Column(String(64), nullable=False, default="manual")
    file_policy = Column(String(16), nullable=False, default="none")
    requires_project_no = Column(Boolean, nullable=False, default=False)
    complete_targets_json = Column(Text, nullable=False, default="[]")
    reject_targets_json = Column(Text, nullable=False, default="[]")
    reject_targets_configured = Column(Boolean, nullable=False, default=True)
    special_targets_json = Column(Text, nullable=False, default="{}")
    reminder_recipients_json = Column(Text, nullable=False, default="[]")
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)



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
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)
    calendar_id = Column(Integer, ForeignKey("work_calendars.id"), nullable=True)
    second_escalation_enabled = Column(Boolean, nullable=False, default=False)
    second_escalation_delay_minutes = Column(Integer, nullable=False, default=60)
    second_recipient_mode = Column(String(16), nullable=False, default="wecom_leader")
    second_manual_recipient_user_ids_json = Column(Text, nullable=False, default="[]")
    third_escalation_enabled = Column(Boolean, nullable=False, default=False)
    third_escalation_delay_minutes = Column(Integer, nullable=False, default=120)
    third_recipient_mode = Column(String(16), nullable=False, default="wecom_leader")
    third_manual_recipient_user_ids_json = Column(Text, nullable=False, default="[]")
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())


class StageReminderLog(Base):
    __tablename__ = "stage_reminder_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    stage_code = Column(String(64), nullable=False)
    reminder_type = Column(String(32), nullable=False)
    trigger_at = Column(DateTime, nullable=False)
    deadline_at = Column(DateTime, nullable=True)
    assignee_user_ids_json = Column(Text, nullable=False, default="[]")
    recipients_json = Column(Text, nullable=False)
    escalation_level = Column(Integer, nullable=False, default=1)
    recipient_source = Column(String(32), nullable=True)
    skip_reason = Column(Text, nullable=True)
    outbox_id = Column(Integer, ForeignKey("notification_outbox.id"), nullable=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())

    __table_args__ = (
        UniqueConstraint("order_id", "stage_code", "reminder_type", "trigger_at", name="uq_stage_reminder_delivery"),
    )


class ReminderEscalationSettings(Base):
    __tablename__ = "reminder_escalation_settings"

    id = Column(Integer, primary_key=True)
    second_delay_minutes = Column(Integer, nullable=False, default=60)
    third_delay_minutes = Column(Integer, nullable=False, default=120)
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())
