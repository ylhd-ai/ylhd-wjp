"""Order and workflow history models."""
from sqlalchemy import Column, Integer, String, DateTime, Float, ForeignKey, Text
from sqlalchemy.sql import func
from app.db.session import Base


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_no = Column(String(32), unique=True, nullable=False, index=True)
    inquiry_no = Column(String(64), unique=True, nullable=True, index=True)
    customer_name = Column(String(128), nullable=False)
    project_no = Column(String(64), nullable=True)
    product_desc = Column(Text)
    amount = Column(Float, default=0.0)
    delivery_date = Column(DateTime)
    current_node_id = Column(Integer, nullable=False, default=1)
    current_stage_code = Column(String(64), nullable=True, index=True)
    workflow_version_id = Column(Integer, ForeignKey("workflow_config_versions.id"), nullable=False, default=1, index=True)
    current_stage_entered_at = Column(DateTime, nullable=False, server_default=func.now())
    status = Column(String(20), default="pending")      # pending/approved/rejected/completed
    version = Column(Integer, default=1)                 # 乐观锁
    created_by = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class OrderHistory(Base):
    __tablename__ = "order_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False, index=True)
    from_node = Column(Integer)
    to_node = Column(Integer)
    from_stage_code = Column(String(64), nullable=True)
    to_stage_code = Column(String(64), nullable=True)
    workflow_version_id = Column(Integer, ForeignKey("workflow_config_versions.id"), nullable=True, index=True)
    action = Column(String(20), nullable=False)          # submit / approve / reject / skip
    operator_id = Column(Integer, ForeignKey("users.id"))
    comment = Column(Text)
    created_at = Column(DateTime, server_default=func.now())


class Approval(Base):
    __tablename__ = "approvals"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False, index=True)
    node_id = Column(Integer, nullable=False)
    approver_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    action = Column(String(20), nullable=False)          # approve / reject
    comment = Column(Text)
    created_at = Column(DateTime, server_default=func.now())


class NotificationOutbox(Base):
    __tablename__ = "notification_outbox"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False, index=True)
    touser = Column(String(256), nullable=False)          # 企微 UserID, 多人用 | 分隔
    msg_type = Column(String(32), default="textcard")
    content = Column(Text)
    status = Column(String(16), default="pending")        # pending / sent / failed
    retry_count = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())


class InquiryFile(Base):
    __tablename__ = "inquiry_files"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    original_name = Column(String(255), nullable=False)
    uploaded_by = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    current_version_id = Column(Integer, nullable=True)
    current_path = Column(String(512), nullable=True)
    content_type = Column(String(128), nullable=True)
    size_bytes = Column(Integer, nullable=False, default=0)
    content_hash = Column(String(64), nullable=True)
    deleted_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class InquiryFileVersion(Base):
    __tablename__ = "inquiry_file_versions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    file_id = Column(Integer, ForeignKey("inquiry_files.id", ondelete="CASCADE"), nullable=False, index=True)
    version_no = Column(Integer, nullable=False)
    relative_path = Column(String(512), nullable=False)
    content_type = Column(String(128), nullable=True)
    size_bytes = Column(Integer, nullable=False, default=0)
    stage_code = Column(String(64), nullable=False)
    saved_by = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    save_source = Column(String(32), nullable=False, default="upload")
    created_at = Column(DateTime, server_default=func.now())


class InquiryFileEvent(Base):
    __tablename__ = "inquiry_file_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    file_id = Column(Integer, ForeignKey("inquiry_files.id", ondelete="SET NULL"), nullable=True, index=True)
    event_type = Column(String(32), nullable=False)
    operator_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    stage_code = Column(String(64), nullable=True)
    detail = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class InquiryEditorSession(Base):
    __tablename__ = "inquiry_editor_sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    file_id = Column(Integer, ForeignKey("inquiry_files.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    document_key = Column(String(128), nullable=False)
    is_open = Column(Integer, nullable=False, default=1)
    has_unsaved_changes = Column(Integer, nullable=False, default=0)
    last_error = Column(String(255), nullable=True)
    saved_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class OrderArchive(Base):
    __tablename__ = "order_archives"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    archive_version = Column(Integer, nullable=False)
    relative_path = Column(String(512), nullable=False)
    archived_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, server_default=func.now())


# Ensure the versioned workflow tables are present whenever the order metadata
# is created (for application startup and isolated model tests alike).
from app.workflow import config_models as _config_models  # noqa: E402, F401
