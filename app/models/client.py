from sqlalchemy import Boolean, CheckConstraint, Column, Integer, String
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.models.base import AuditMixin


class Klient(Base, AuditMixin):
    """Rental customer profile and borrowing limits."""

    __tablename__ = "klient"
    __table_args__ = (
        CheckConstraint(
            "limit_wypozyczen BETWEEN 1 AND 20",
            name="chk_klient_limit_wypozyczen",
        ),
    )

    id_klient = Column(Integer, primary_key=True, index=True)
    imie = Column(String(60), nullable=False)
    nazwisko = Column(String(80), nullable=False)
    email = Column(String(120), unique=True, nullable=False)
    telefon = Column(String(20), nullable=False)
    limit_wypozyczen = Column(Integer, default=5, nullable=False)
    czy_zablokowany = Column(Boolean, default=False, nullable=False)

    wypozyczenia = relationship("Wypozyczenie", back_populates="klient")
