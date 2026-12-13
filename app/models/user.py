from sqlalchemy import Boolean, CheckConstraint, Column, DateTime, Integer, String

from app.core.database import Base
from app.models.base import utc_now_naive


class User(Base):
    """Operator/manager/admin account for API authentication and RBAC."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('PRACOWNIK', 'MENEDZER', 'ADMIN')",
            name="chk_user_role",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(120), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(140), nullable=False)
    role = Column(String(20), default="PRACOWNIK", nullable=False)
    is_admin = Column(Boolean, default=False, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=utc_now_naive, nullable=False)
    updated_at = Column(
        DateTime, default=utc_now_naive, onupdate=utc_now_naive, nullable=False
    )
