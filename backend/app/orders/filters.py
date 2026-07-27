"""Shared date-condition helpers for order filtering.

Used by both dashboard summary queries and order list filtering
to ensure card counts match list results exactly.
"""
from sqlalchemy import func
from app.config import get_settings


def _is_mysql() -> bool:
    return "mysql" in get_settings().database_url


def week_cond(col):
    """Return a SQLAlchemy condition matching the current ISO week."""
    if _is_mysql():
        return func.date_format(col, "%Y-%u") == func.date_format(func.now(), "%Y-%u")
    return func.strftime("%Y-%W", col) == func.strftime("%Y-%W", func.now())


def month_cond(col):
    """Return a SQLAlchemy condition matching the current month."""
    if _is_mysql():
        return func.date_format(col, "%Y-%m") == func.date_format(func.now(), "%Y-%m")
    return func.strftime("%Y-%m", col) == func.strftime("%Y-%m", func.now())
