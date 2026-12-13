from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime


def utc_now_naive() -> datetime:
    """Return current UTC timestamp without tzinfo to match PostgreSQL TIMESTAMP columns."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class AuditMixin:
    """Shared audit columns present on FilmRent domain tables."""

    created_at = Column(DateTime, default=utc_now_naive, nullable=False)
    updated_at = Column(
        DateTime, default=utc_now_naive, onupdate=utc_now_naive, nullable=False
    )
    is_active = Column(Boolean, default=True, nullable=False)
