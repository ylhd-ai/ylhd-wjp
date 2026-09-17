"""Multi-level approval models for the workflow system.

Lays on top of the existing 6-node fixed graph. Each node can have
1..N approval levels; each level has 1..N approvers; orders track
which level they are currently in.
"""
from sqlalchemy import (
    Column, Integer, String, Text, DateTime, ForeignKey, UniqueConstraint, Index
)
from sqlalchemy.sql import func
from app.db.session import Base


# 6 fixed workflow nodes defined in app/workflow/graph.py
NODES = {1, 2, 3, 4, 5, 6}


class NodeApprovalLevel(Base):
    """An approval level belonging to a workflow node.

    A node may have multiple levels (level_order 1..N). Levels execute
    in ascending order. Each level is either sequential (any one
    approver passes -> level done) or parallel (required_count
    approvers must pass -> level done).

    Versioning:
      - Each (node_id, level_order) may have multiple version rows
      - The "active" version for new orders is the max(version) row
      - When admin edits a level, a new version row is inserted; the
        old row remains for historical audit
      - Running orders carry a snapshot of `version` in
        OrderCurrentLevel.level_version so they keep using the config
        they entered with
    """
    __tablename__ = "node_approval_levels"

    id = Column(Integer, primary_key=True, autoincrement=True)
    node_id = Column(Integer, nullable=False, index=True)
    level_order = Column(Integer, nullable=False)            # 1..N
    version = Column(Integer, nullable=False, default=1)     # 1..N (monotonically increasing per (node_id, level_order))
    name = Column(String(64), nullable=False, default="")     # optional display name
    approval_mode = Column(String(20), nullable=False, default="parallel")  # sequential | parallel
    required_count = Column(Integer, nullable=False, default=1)
    is_active = Column(Integer, nullable=False, default=1)  # 1=active (latest for its level_order), 0=soft-deleted/historical
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint("node_id", "level_order", "version", name="uq_node_level_order_version"),
        Index("ix_node_level_order_version", "node_id", "level_order", "version"),
    )


class LevelApprover(Base):
    """A user assigned to approve a particular level (scoped by version)."""
    __tablename__ = "level_approvers"

    id = Column(Integer, primary_key=True, autoincrement=True)
    level_id = Column(Integer, ForeignKey("node_approval_levels.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    version = Column(Integer, nullable=False, default=1)   # matches NodeApprovalLevel.version at creation time
    created_at = Column(DateTime, server_default=func.now())

    __table_args__ = (
        UniqueConstraint("level_id", "user_id", "version", name="uq_level_user_version"),
    )


class OrderCurrentLevel(Base):
    """Tracks the level a particular order is currently waiting on.

    Created when an order first enters a node that has level config.
    Updated as levels complete. Removed once the node is finished.

    `level_version` is a snapshot of NodeApprovalLevel.version at the
    moment the order entered this level. Approval matching uses
    (level_id, user_id, version=level_version) so edits to a level do
    not affect orders that have already entered it.
    """
    __tablename__ = "order_current_levels"

    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), primary_key=True)
    node_id = Column(Integer, nullable=False)
    current_level_id = Column(Integer, ForeignKey("node_approval_levels.id"), nullable=False)
    level_version = Column(Integer, nullable=False, default=1)   # snapshot
    level_status = Column(String(20), nullable=False, default="in_progress")
    # in_progress | approved | rejected
    approved_count = Column(Integer, nullable=False, default=0)
    last_action_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    # For rollback: where to go on reject (current_node_start | prev_level | prev_node)
    reject_target = Column(String(32), nullable=True)
    # Snapshot of the level/node that was active when rejection happened
    original_level_id = Column(Integer, ForeignKey("node_approval_levels.id"), nullable=True)
    original_node_id = Column(Integer, nullable=True)


class LevelApprovalRecord(Base):
    """Audit log of every approval action taken within a level."""
    __tablename__ = "level_approval_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    level_id = Column(Integer, ForeignKey("node_approval_levels.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    action = Column(String(20), nullable=False)  # approve | reject
    comment = Column(Text)
    created_at = Column(DateTime, server_default=func.now(), index=True)


class OrderStageAssignee(Base):
    """Administrator-configured processors for a material update stage."""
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
    completion_mode = Column(String(16), nullable=False, default="any")  # any | all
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
