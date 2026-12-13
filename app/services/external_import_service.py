from typing import List
import httpx
from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.catalog import Gatunek, KategoriaCenowa, Osoba
from app.models.movie import Film, FilmGatunek, FilmOsoba
from app.schemas.movie import (
    ExternalImportRequest,
    ExternalImportResponse,
    FilmCreatedResponse,
)

ITUNES_SEARCH_URL = "https://itunes.apple.com/search"


def _get_or_create_genre(db: Session, genre_name: str) -> Gatunek:
    clean_name = genre_name.strip()[:50]
    existing = (
        db.query(Gatunek)
        .filter(func.lower(Gatunek.nazwa) == clean_name.lower())
        .first()
    )
    if existing:
        existing.is_active = True
        return existing
    gat = Gatunek(nazwa=clean_name)
    db.add(gat)
    db.flush()
    return gat


def _get_or_create_person(db: Session, full_name: str) -> Osoba:
    parts = [p for p in full_name.strip().split() if p]
    if len(parts) >= 2:
        imie = parts[0][:60]
        nazwisko = " ".join(parts[1:])[:80]
    else:
        imie = (parts[0] if parts else "Nieznany")[:60]
        nazwisko = "Reżyser"

    existing = (
        db.query(Osoba)
        .filter(
            func.lower(Osoba.imie) == imie.lower(),
            func.lower(Osoba.nazwisko) == nazwisko.lower(),
        )
        .first()
    )
    if existing:
        existing.is_active = True
        return existing
    osoba = Osoba(imie=imie, nazwisko=nazwisko)
    db.add(osoba)
    db.flush()
    return osoba


def importuj_filmy_z_itunes(
    db: Session, payload: ExternalImportRequest
) -> ExternalImportResponse:
    """Fetch movie metadata from the public iTunes Search API and seed catalog."""
    kat = (
        db.query(KategoriaCenowa)
        .filter(
            KategoriaCenowa.id_kategoria == payload.id_kategoria,
            KategoriaCenowa.is_active.is_(True),
        )
        .first()
    )
    if not kat:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Kategoria cenowa nie istnieje lub jest nieaktywna.",
        )

    try:
        with httpx.Client(timeout=settings.EXTERNAL_API_TIMEOUT_SECONDS) as client:
            resp = client.get(
                ITUNES_SEARCH_URL,
                params={
                    "term": payload.zapytanie,
                    "media": "movie",
                    "entity": "movie",
                    "limit": payload.limit,
                },
            )
            resp.raise_for_status()
            items = resp.json().get("results", [])
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=f"Przekroczono czas oczekiwania na zewnętrzne API: {exc}",
        )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Błąd komunikacji z zewnętrznym API: {exc}",
        )

    imported: List[FilmCreatedResponse] = []
    skipped: List[str] = []

    for entry in items:
        title = (entry.get("trackName") or "").strip()[:150]
        if not title:
            continue

        release_raw = entry.get("releaseDate", "")
        try:
            year = int(release_raw[:4])
        except (ValueError, TypeError):
            year = 2000
        if not (1888 <= year <= 2100):
            year = 2000

        duplicate = (
            db.query(Film)
            .filter(
                func.lower(Film.tytul) == title.lower(),
                Film.rok_premiery == year,
                Film.is_active.is_(True),
            )
            .first()
        )
        if duplicate:
            skipped.append(f"{title} ({year})")
            continue

        film = Film(
            tytul=title,
            rok_premiery=year,
            id_kategoria=kat.id_kategoria,
        )
        db.add(film)
        db.flush()

        genre_name = entry.get("primaryGenreName")
        if genre_name:
            gat = _get_or_create_genre(db, genre_name)
            db.add(FilmGatunek(id_film=film.id_film, id_gatunek=gat.id_gatunek))

        director_name = entry.get("artistName")
        if director_name:
            director = _get_or_create_person(db, director_name)
            db.add(
                FilmOsoba(
                    id_film=film.id_film,
                    id_osoba=director.id_osoba,
                    rola="REŻYSER",
                )
            )

        imported.append(
            FilmCreatedResponse(
                id_film=film.id_film,
                tytul=film.tytul,
                komunikat="Zaimportowano z iTunes Search API.",
            )
        )

    db.commit()
    return ExternalImportResponse(
        zrodlo="iTunes Search API",
        zaimportowane_filmy=imported,
        pominiete_duplikaty=skipped,
    )
