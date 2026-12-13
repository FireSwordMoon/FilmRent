from sqlalchemy import CheckConstraint, Column, Integer, Numeric, String
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.models.base import AuditMixin


class KategoriaCenowa(Base, AuditMixin):
    """Pricing category dictionary (e.g., Nowość, Standard, Klasyka)."""

    __tablename__ = "kategoria_cenowa"
    __table_args__ = (
        CheckConstraint("stawka_doba > 0", name="chk_kategoria_stawka_positive"),
    )

    id_kategoria = Column(Integer, primary_key=True, index=True)
    nazwa = Column(String(50), unique=True, nullable=False)
    stawka_doba = Column(Numeric(6, 2), nullable=False)

    filmy = relationship("Film", back_populates="kategoria")


class TypNosnika(Base, AuditMixin):
    """Media format dictionary with price multiplier (e.g., DVD, Blu-ray, 4K Ultra HD)."""

    __tablename__ = "typ_nosnika"
    __table_args__ = (
        CheckConstraint("mnoznik_ceny > 0", name="chk_nosnik_mnoznik_positive"),
    )

    id_typ_nosnika = Column(Integer, primary_key=True, index=True)
    nazwa = Column(String(50), unique=True, nullable=False)
    mnoznik_ceny = Column(Numeric(4, 2), default=1.00, nullable=False)

    egzemplarze = relationship("Egzemplarz", back_populates="typ_nosnika")


class Gatunek(Base, AuditMixin):
    """Movie genre dictionary."""

    __tablename__ = "gatunek"

    id_gatunek = Column(Integer, primary_key=True, index=True)
    nazwa = Column(String(50), unique=True, nullable=False)


class Osoba(Base, AuditMixin):
    """Person dictionary (directors and actors)."""

    __tablename__ = "osoba"

    id_osoba = Column(Integer, primary_key=True, index=True)
    imie = Column(String(60), nullable=False)
    nazwisko = Column(String(80), nullable=False)
