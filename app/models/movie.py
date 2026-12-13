from sqlalchemy import CheckConstraint, Column, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.models.base import AuditMixin


class FilmGatunek(Base):
    """Association table between films and genres."""

    __tablename__ = "film_gatunek"

    id_film = Column(
        Integer, ForeignKey("film.id_film", ondelete="CASCADE"), primary_key=True
    )
    id_gatunek = Column(
        Integer, ForeignKey("gatunek.id_gatunek", ondelete="RESTRICT"), primary_key=True
    )


class FilmOsoba(Base):
    """Association table between films, people, and their role ('REŻYSER' | 'AKTOR')."""

    __tablename__ = "film_osoba"
    __table_args__ = (
        CheckConstraint(
            "rola IN ('REŻYSER', 'REZYSER', 'AKTOR')",
            name="chk_film_osoba_rola",
        ),
    )

    id_film = Column(
        Integer, ForeignKey("film.id_film", ondelete="CASCADE"), primary_key=True
    )
    id_osoba = Column(
        Integer, ForeignKey("osoba.id_osoba", ondelete="RESTRICT"), primary_key=True
    )
    rola = Column(String(20), primary_key=True)


class Film(Base, AuditMixin):
    """Movie catalog entry."""

    __tablename__ = "film"
    __table_args__ = (
        CheckConstraint(
            "rok_premiery BETWEEN 1888 AND 2100", name="chk_film_rok_premiery"
        ),
    )

    id_film = Column(Integer, primary_key=True, index=True)
    id_kategoria = Column(
        Integer, ForeignKey("kategoria_cenowa.id_kategoria"), nullable=False
    )
    tytul = Column(String(150), nullable=False)
    rok_premiery = Column(Integer, nullable=False)

    kategoria = relationship("KategoriaCenowa", back_populates="filmy")
    egzemplarze = relationship("Egzemplarz", back_populates="film")
    gatunki = relationship("Gatunek", secondary="film_gatunek", viewonly=True)
    osoby = relationship("Osoba", secondary="film_osoba", viewonly=True)


class Egzemplarz(Base, AuditMixin):
    """Physical copy of a movie identified by barcode."""

    __tablename__ = "egzemplarz"
    __table_args__ = (
        CheckConstraint(
            "status IN ('DOSTEPNY', 'WYPOZYCZONY', 'ZAREZERWOWANY', 'USZKODZONY')",
            name="chk_egzemplarz_status",
        ),
    )

    id_egzemplarz = Column(Integer, primary_key=True, index=True)
    id_film = Column(Integer, ForeignKey("film.id_film"), nullable=False)
    id_typ_nosnika = Column(
        Integer, ForeignKey("typ_nosnika.id_typ_nosnika"), nullable=False
    )
    kod_kreskowy = Column(String(50), unique=True, nullable=False)
    status = Column(String(20), default="DOSTEPNY", nullable=False)

    film = relationship("Film", back_populates="egzemplarze")
    typ_nosnika = relationship("TypNosnika", back_populates="egzemplarze")
    wypozyczenia = relationship("Wypozyczenie", back_populates="egzemplarz")
