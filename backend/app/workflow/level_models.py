"""Stage-processing models for the continuous workflow."""
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.sql import func
from app.db.session import Base


class OrderStageAssignee(Base):
    """Administrator-configured processors for a workflow stage."""
    __tablename__ = "order_stage_assignees"

    id = Column(Integer, primary_key=True, autoincrement=True)
    stage_code = Column(String(64), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = Column(DateTime, server_default=func.now())

    __table_args__ = (
        UniqueConstraint("stage_code", "user_id", name="uq_stage_assignee"),
    )


class OrderStageConfig(Base):
    """Administrator-owned processing rules for one continuous-flow stage."""
    __tablename__ = "order_stage_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    stage_code = Column(String(64), nullable=False, unique=True, index=True)
    completion_mode = Column(String(16), nullable=False, default="any")
    allowed_return_stage_codes = Column(Text, nullable=False, default="")
    allowed_skip_stage_codes = Column(Text, nullable=False, default="")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if self.completion_mode is None:
            self.completion_mode = "any"
        if self.allowed_return_stage_codes is None:
            self.allowed_return_stage_codes = ""
        if self.allowed_skip_stage_codes is None:
            self.allowed_skip_stage_codes = ""