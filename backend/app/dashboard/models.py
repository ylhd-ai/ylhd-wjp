"""Dashboard-only data models."""
from sqlalchemy import Column, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.sql import func
from sqlalchemy import event
from sqlalchemy.orm import Session, relationship
from app.orders.models import OrderHistory

from app.db.session import Base


class DashboardActivity(Base):
    """Short-lived activity feed record for the dashboard."""

    __tablename__ = "dashboard_activity"

    id = Column(Integer, primary_key=True, autoincrement=True)
    history_id = Column(
        Integer,
        ForeignKey("order_history.id"),
        nullable=False,
        unique=True,
        index=True,
    )
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False, index=True)
    from_node = Column(Integer)
    to_node = Column(Integer)
    action = Column(String(20), nullable=False)
    operator_id = Column(Integer, ForeignKey("users.id"))
    comment = Column(Text)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    history = relationship("OrderHistory")

    __table_args__ = (Index("ix_dashboard_activity_created_at", "created_at"),)


@event.listens_for(Session, "before_flush")
def mirror_new_order_history(session, flush_context, instances):
    """Mirror every newly written audit event into the short-lived feed."""
    for history in list(session.new):
        if isinstance(history, OrderHistory):
            session.add(
                DashboardActivity(
                    history=history,
                    order_id=history.order_id,
                    from_node=history.from_node,
                    to_node=history.to_node,
                    action=history.action,
                    operator_id=history.operator_id,
                    comment=history.comment,
                    created_at=history.created_at,
                )
            )
