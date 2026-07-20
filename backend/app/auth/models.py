"""User authentication and permission models."""
from sqlalchemy import Column, Integer, String, Boolean, DateTime
from sqlalchemy.sql import func
from app.db.session import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    wecom_userid = Column(String(64), unique=True, nullable=False, index=True)
    display_name = Column(String(64), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), default="viewer")       # admin / approver / viewer
    is_active = Column(Boolean, default=True)          # 本地冻结开关
    wecom_status = Column(Integer, default=1)           # 1=启用 0=已离职（企微同步）
    wecom_synced_at = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now())


class NodeApprover(Base):
    __tablename__ = "node_approvers"

    id = Column(Integer, primary_key=True, autoincrement=True)
    node_id = Column(Integer, nullable=False)
    user_id = Column(Integer, nullable=False)
    approval_mode = Column(String(20), default="any")  # any=抢单, all=会签


class NodeTransition(Base):
    __tablename__ = "node_transitions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    from_node = Column(Integer, nullable=False)
    to_node = Column(Integer, nullable=False)
