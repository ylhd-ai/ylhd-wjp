"""User authentication and permission models."""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey
from sqlalchemy.sql import func
from app.db.session import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    wecom_userid = Column(String(64), unique=True, nullable=False, index=True)
    display_name = Column(String(64), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), default="user")       # developer_admin / admin / user
    is_active = Column(Boolean, default=True)          # 本地冻结开关
    can_create_orders = Column(Boolean, default=False, nullable=False)
    wecom_status = Column(Integer, default=1)           # 1=启用 0=已离职（企微同步）
    wecom_synced_at = Column(DateTime)
    is_leader_in_dept = Column(Boolean, nullable=False, default=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True, index=True)
    active_session_id = Column(String(64), nullable=True, index=True)
    active_session_expires_at = Column(DateTime, nullable=True)
    active_session_last_seen_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())



class Department(Base):
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(64), nullable=False, unique=True, index=True)
    name = Column(String(128), nullable=False)
    default_calendar_id = Column(Integer, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, server_default=func.now())

class NodeTransition(Base):
    __tablename__ = "node_transitions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    from_node = Column(Integer, nullable=False)
    to_node = Column(Integer, nullable=False)
