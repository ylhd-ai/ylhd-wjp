"""Order and workflow history models."""
from sqlalchemy import Column, Integer, String, DateTime, Float, ForeignKey, Text
from sqlalchemy.sql import func
from app.db.session import Base


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_no = Column(String(32), unique=True, nullable=False, index=True)
    customer_name = Column(String(128), nullable=False)
    product_desc = Column(Text)
    amount = Column(Float, default=0.0)
    delivery_date = Column(DateTime)
    current_node_id = Column(Integer, nullable=False, default=1)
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
