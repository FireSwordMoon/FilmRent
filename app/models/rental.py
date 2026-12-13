from datetime import date
from decimal import Decimal
from sqlalchemy import Boolean, CheckConstraint, Column, Date, ForeignKey, Integer, Numeric
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.models.base import AuditMixin


class Wypozyczenie(Base, AuditMixin):
    """Movie copy rental transaction (1:N with Klient and Egzemplarz, 1:1 with OplataKarna)."""

    __tablename__ = "wypozyczenie"
    __table_args__ = (
        CheckConstraint("koszt_stawka >= 0", name="chk_koszt_stawka_non_negative"),
        CheckConstraint("planowana_data >= data_wypozyczenia", name="chk_planowana_data"),
        CheckConstraint(
            "data_zwrotu IS NULL OR data_zwrotu >= data_wypozyczenia",
            name="chk_data_zwrotu",
        ),
    )

    id_wypozyczenie = Column(Integer, primary_key=True, index=True)
    id_egzemplarz = Column(
        Integer, ForeignKey("egzemplarz.id_egzemplarz"), nullable=False
    )
    id_klient = Column(Integer, ForeignKey("klient.id_klient"), nullable=False)
    data_wypozyczenia = Column(Date, default=date.today, nullable=False)
    planowana_data = Column(Date, nullable=False)
    data_zwrotu = Column(Date, nullable=True)
    koszt_stawka = Column(Numeric(6, 2), nullable=False)

    egzemplarz = relationship("Egzemplarz", back_populates="wypozyczenia")
    klient = relationship("Klient", back_populates="wypozyczenia")
    oplata_karna = relationship(
        "OplataKarna",
        back_populates="wypozyczenie",
        uselist=False,
        cascade="all, delete-orphan",
    )

    @property
    def kwota_kary(self) -> Decimal:
        """Return associated penalty amount or 0.00 if no late fee exists."""
        if self.oplata_karna and self.oplata_karna.is_active:
            return Decimal(self.oplata_karna.kwota)
        return Decimal("0.00")


class OplataKarna(Base, AuditMixin):
    """Late return penalty record in an explicit 1:1 relationship with Wypozyczenie."""

    __tablename__ = "oplata_karna"
    __table_args__ = (
        CheckConstraint("kwota > 0", name="chk_oplata_karna_positive"),
    )

    id_kara = Column(Integer, primary_key=True, index=True)
    id_wypozyczenie = Column(
        Integer,
        ForeignKey("wypozyczenie.id_wypozyczenie"),
        unique=True,
        nullable=False,
    )
    kwota = Column(Numeric(6, 2), nullable=False)
    is_paid = Column(Boolean, default=False, nullable=False)

    wypozyczenie = relationship("Wypozyczenie", back_populates="oplata_karna")
