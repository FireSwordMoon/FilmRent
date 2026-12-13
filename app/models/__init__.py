"""Export all SQLAlchemy ORM models so Alembic autogenerate detects every table."""

from app.core.database import Base
from app.models.base import AuditMixin
from app.models.catalog import Gatunek, KategoriaCenowa, Osoba, TypNosnika
from app.models.client import Klient
from app.models.movie import Egzemplarz, Film, FilmGatunek, FilmOsoba
from app.models.rental import OplataKarna, Wypozyczenie
from app.models.user import User

__all__ = [
    "Base",
    "AuditMixin",
    "KategoriaCenowa",
    "TypNosnika",
    "Gatunek",
    "Osoba",
    "FilmGatunek",
    "FilmOsoba",
    "Film",
    "Egzemplarz",
    "Klient",
    "Wypozyczenie",
    "OplataKarna",
    "User",
]
