"""Pytest fixtures for isolated FilmRent backend API tests on PostgreSQL."""

from collections.abc import AsyncGenerator, Generator
from decimal import Decimal
import os

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import get_db
from app.main import app
from app.models import (
    Base,
    Egzemplarz,
    Film,
    FilmGatunek,
    FilmOsoba,
    Gatunek,
    KategoriaCenowa,
    Klient,
    Osoba,
    TypNosnika,
)

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+psycopg2://filmrent_user:filmrent_password@localhost:5432/filmrent_test_db",
)

test_engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=test_engine,
)


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Create a fresh isolated PostgreSQL schema for each test."""
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=test_engine)


@pytest_asyncio.fixture()
async def client(db_session: Session) -> AsyncGenerator[AsyncClient, None]:
    """Provide an async HTTP client wired to the isolated PostgreSQL test DB session."""

    def override_get_db() -> Generator[Session, None, None]:
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest.fixture()
def seeded_catalog(db_session: Session) -> dict[str, int]:
    """Populate minimum catalog and client fixtures for rental workflow tests."""
    kat = KategoriaCenowa(nazwa="Nowość", stawka_doba=Decimal("10.00"))
    typ_br = TypNosnika(nazwa="Blu-ray", mnoznik_ceny=Decimal("1.50"))
    gat = Gatunek(nazwa="Sci-Fi")
    rezyser = Osoba(imie="Denis", nazwisko="Villeneuve")
    db_session.add_all([kat, typ_br, gat, rezyser])
    db_session.flush()

    film = Film(
        tytul="Diuna: Część Druga",
        rok_premiery=2024,
        id_kategoria=kat.id_kategoria,
    )
    db_session.add(film)
    db_session.flush()

    db_session.add_all(
        [
            FilmGatunek(id_film=film.id_film, id_gatunek=gat.id_gatunek),
            FilmOsoba(
                id_film=film.id_film,
                id_osoba=rezyser.id_osoba,
                rola="REŻYSER",
            ),
        ]
    )

    egz1 = Egzemplarz(
        id_film=film.id_film,
        id_typ_nosnika=typ_br.id_typ_nosnika,
        kod_kreskowy="FR-BR-001",
        status="DOSTEPNY",
    )
    egz2 = Egzemplarz(
        id_film=film.id_film,
        id_typ_nosnika=typ_br.id_typ_nosnika,
        kod_kreskowy="FR-BR-002",
        status="DOSTEPNY",
    )
    klient = Klient(
        imie="Jan",
        nazwisko="Kowalski",
        email="jan.kowalski@example.com",
        telefon="+48 500 600 700",
        limit_wypozyczen=1,
    )
    db_session.add_all([egz1, egz2, klient])
    db_session.commit()

    return {
        "id_kategoria": kat.id_kategoria,
        "id_typ_nosnika": typ_br.id_typ_nosnika,
        "id_gatunek": gat.id_gatunek,
        "id_osoba": rezyser.id_osoba,
        "id_film": film.id_film,
        "id_klient": klient.id_klient,
    }
