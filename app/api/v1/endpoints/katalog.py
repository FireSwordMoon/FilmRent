from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_roles
from app.schemas.movie import (
    EgzemplarzCreate,
    EgzemplarzCreatedResponse,
    EgzemplarzResponse,
    EgzemplarzStatusResponse,
    EgzemplarzStatusUpdate,
    ExternalImportRequest,
    ExternalImportResponse,
    FilmCreate,
    FilmCreatedResponse,
    FilmDetailResponse,
    FilmListItemResponse,
    FilmUpdate,
    GatunekCreate,
    GatunekResponse,
    KategoriaCenowaCreate,
    KategoriaCenowaResponse,
    KategoriaCenowaUpdate,
    OsobaCreate,
    OsobaResponse,
    OsobaUpdate,
    TypNosnikaCreate,
    TypNosnikaResponse,
    TypNosnikaUpdate,
)
from app.services import external_import_service, movie_service

router = APIRouter(
    prefix="/katalog",
    tags=["Katalog Filmów, Słowników i Egzemplarzy (WB.01)"],
)


# --- Kategorie Cenowe ---


@router.get(
    "/kategorie",
    response_model=List[KategoriaCenowaResponse],
    summary="Lista aktywnych kategorii cenowych",
)
def lista_kategorii(db: Session = Depends(get_db)) -> List[KategoriaCenowaResponse]:
    return movie_service.lista_kategorii(db)


@router.post(
    "/kategorie",
    response_model=KategoriaCenowaResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Dodanie kategorii cenowej (Menedżer)",
    dependencies=[Depends(require_roles("MENEDZER", "ADMIN"))],
)
def utworz_kategorie(
    payload: KategoriaCenowaCreate, db: Session = Depends(get_db)
) -> KategoriaCenowaResponse:
    return movie_service.utworz_kategorie(db, payload)


@router.patch(
    "/kategorie/{id_kategoria}",
    response_model=KategoriaCenowaResponse,
    summary="Edycja cennika kategorii (Menedżer)",
    dependencies=[Depends(require_roles("MENEDZER", "ADMIN"))],
)
def aktualizuj_kategorie(
    id_kategoria: int,
    payload: KategoriaCenowaUpdate,
    db: Session = Depends(get_db),
) -> KategoriaCenowaResponse:
    return movie_service.aktualizuj_kategorie(db, id_kategoria, payload)


@router.delete(
    "/kategorie/{id_kategoria}",
    summary="Soft-delete kategorii cenowej (Menedżer)",
    dependencies=[Depends(require_roles("MENEDZER", "ADMIN"))],
)
def usun_kategorie(
    id_kategoria: int, db: Session = Depends(get_db)
) -> dict[str, str]:
    return movie_service.usun_kategorie_soft(db, id_kategoria)


# --- Typy Nośników ---


@router.get(
    "/nosniki",
    response_model=List[TypNosnikaResponse],
    summary="Lista aktywnych typów nośników",
)
def lista_nosnikow(db: Session = Depends(get_db)) -> List[TypNosnikaResponse]:
    return movie_service.lista_nosnikow(db)


@router.post(
    "/nosniki",
    response_model=TypNosnikaResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Dodanie typu nośnika i mnożnika ceny (Menedżer)",
    dependencies=[Depends(require_roles("MENEDZER", "ADMIN"))],
)
def utworz_nosnik(
    payload: TypNosnikaCreate, db: Session = Depends(get_db)
) -> TypNosnikaResponse:
    return movie_service.utworz_nosnik(db, payload)


@router.patch(
    "/nosniki/{id_typ_nosnika}",
    response_model=TypNosnikaResponse,
    summary="Edycja mnożnika typu nośnika (Menedżer)",
    dependencies=[Depends(require_roles("MENEDZER", "ADMIN"))],
)
def aktualizuj_nosnik(
    id_typ_nosnika: int,
    payload: TypNosnikaUpdate,
    db: Session = Depends(get_db),
) -> TypNosnikaResponse:
    return movie_service.aktualizuj_nosnik(db, id_typ_nosnika, payload)


@router.delete(
    "/nosniki/{id_typ_nosnika}",
    summary="Soft-delete typu nośnika (Menedżer)",
    dependencies=[Depends(require_roles("MENEDZER", "ADMIN"))],
)
def usun_nosnik(
    id_typ_nosnika: int, db: Session = Depends(get_db)
) -> dict[str, str]:
    return movie_service.usun_nosnik_soft(db, id_typ_nosnika)


# --- Gatunki ---


@router.get(
    "/gatunki",
    response_model=List[GatunekResponse],
    summary="Lista aktywnych gatunków filmowych",
)
def lista_gatunkow(db: Session = Depends(get_db)) -> List[GatunekResponse]:
    return movie_service.lista_gatunkow(db)


@router.post(
    "/gatunki",
    response_model=GatunekResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Dodanie nowego gatunku",
    dependencies=[Depends(require_roles("PRACOWNIK", "MENEDZER", "ADMIN"))],
)
def utworz_gatunek(
    payload: GatunekCreate, db: Session = Depends(get_db)
) -> GatunekResponse:
    return movie_service.utworz_gatunek(db, payload)


@router.delete(
    "/gatunki/{id_gatunek}",
    summary="Soft-delete gatunku",
    dependencies=[Depends(require_roles("MENEDZER", "ADMIN"))],
)
def usun_gatunek(
    id_gatunek: int, db: Session = Depends(get_db)
) -> dict[str, str]:
    return movie_service.usun_gatunek_soft(db, id_gatunek)


# --- Osoby (Reżyserzy i Aktorzy) ---


@router.get(
    "/osoby",
    response_model=List[OsobaResponse],
    summary="Lista reżyserów i aktorów",
)
def lista_osob(
    szukaj: Optional[str] = Query(None),
    db: Session = Depends(get_db),
) -> List[OsobaResponse]:
    return movie_service.lista_osob(db, szukaj=szukaj)


@router.post(
    "/osoby",
    response_model=OsobaResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Dodanie reżysera lub aktora",
    dependencies=[Depends(require_roles("PRACOWNIK", "MENEDZER", "ADMIN"))],
)
def utworz_osobe(
    payload: OsobaCreate, db: Session = Depends(get_db)
) -> OsobaResponse:
    return movie_service.utworz_osobe(db, payload)


@router.patch(
    "/osoby/{id_osoba}",
    response_model=OsobaResponse,
    summary="Aktualizacja danych osoby",
    dependencies=[Depends(require_roles("PRACOWNIK", "MENEDZER", "ADMIN"))],
)
def aktualizuj_osobe(
    id_osoba: int, payload: OsobaUpdate, db: Session = Depends(get_db)
) -> OsobaResponse:
    return movie_service.aktualizuj_osobe(db, id_osoba, payload)


@router.delete(
    "/osoby/{id_osoba}",
    summary="Soft-delete osoby",
    dependencies=[Depends(require_roles("MENEDZER", "ADMIN"))],
)
def usun_osobe(
    id_osoba: int, db: Session = Depends(get_db)
) -> dict[str, str]:
    return movie_service.usun_osobe_soft(db, id_osoba)


# --- Filmy ---


@router.get(
    "/filmy",
    response_model=List[FilmListItemResponse],
    summary="Przeglądanie i wyszukiwanie filmów w katalogu",
)
def lista_filmow(
    tytul: Optional[str] = Query(None),
    gatunek: Optional[str] = Query(None),
    rezyser: Optional[str] = Query(None),
    rok_od: Optional[int] = Query(None, ge=1888, le=2100),
    rok_do: Optional[int] = Query(None, ge=1888, le=2100),
    tylko_dostepne: bool = Query(False),
    db: Session = Depends(get_db),
) -> List[FilmListItemResponse]:
    return movie_service.lista_filmow(
        db,
        tytul=tytul,
        gatunek=gatunek,
        rezyser=rezyser,
        rok_od=rok_od,
        rok_do=rok_do,
        tylko_dostepne=tylko_dostepne,
    )


@router.get(
    "/filmy/{id_film}",
    response_model=FilmDetailResponse,
    summary="Szczegóły filmu wraz z listą egzemplarzy",
)
def pobierz_film(
    id_film: int, db: Session = Depends(get_db)
) -> FilmDetailResponse:
    return movie_service.pobierz_film(db, id_film)


@router.post(
    "/filmy",
    response_model=FilmCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Dodanie filmu do katalogu",
    dependencies=[Depends(require_roles("PRACOWNIK", "MENEDZER", "ADMIN"))],
)
def dodaj_film(
    payload: FilmCreate, db: Session = Depends(get_db)
) -> FilmCreatedResponse:
    return movie_service.dodaj_film(db, payload)


@router.patch(
    "/filmy/{id_film}",
    response_model=FilmDetailResponse,
    summary="Edycja metadanych filmu i obsady",
    dependencies=[Depends(require_roles("PRACOWNIK", "MENEDZER", "ADMIN"))],
)
def aktualizuj_film(
    id_film: int, payload: FilmUpdate, db: Session = Depends(get_db)
) -> FilmDetailResponse:
    return movie_service.aktualizuj_film(db, id_film, payload)


@router.delete(
    "/filmy/{id_film}",
    summary="Soft-delete filmu",
    dependencies=[Depends(require_roles("MENEDZER", "ADMIN"))],
)
def usun_film(id_film: int, db: Session = Depends(get_db)) -> dict[str, str]:
    return movie_service.usun_film_soft(db, id_film)


@router.post(
    "/import-zewnetrzny",
    response_model=ExternalImportResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Import filmów z zewnętrznego API (iTunes Search API)",
    dependencies=[Depends(require_roles("PRACOWNIK", "MENEDZER", "ADMIN"))],
)
def import_zewnetrzny(
    payload: ExternalImportRequest, db: Session = Depends(get_db)
) -> ExternalImportResponse:
    return external_import_service.importuj_filmy_z_itunes(db, payload)


# --- Egzemplarze ---


@router.post(
    "/egzemplarze",
    response_model=EgzemplarzCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Rejestracja egzemplarza nośnika",
    dependencies=[Depends(require_roles("PRACOWNIK", "MENEDZER", "ADMIN"))],
)
def dodaj_egzemplarz(
    payload: EgzemplarzCreate, db: Session = Depends(get_db)
) -> EgzemplarzCreatedResponse:
    return movie_service.dodaj_egzemplarz(db, payload)


@router.get(
    "/egzemplarze",
    response_model=List[EgzemplarzResponse],
    summary="Przeglądanie egzemplarzy z filtrowaniem",
)
def lista_egzemplarzy(
    tylko_dostepne: bool = Query(False),
    tytul: Optional[str] = Query(None),
    id_film: Optional[int] = Query(None, gt=0),
    status_filtru: Optional[str] = Query(None, alias="status"),
    db: Session = Depends(get_db),
) -> List[EgzemplarzResponse]:
    return movie_service.lista_egzemplarzy(
        db,
        tylko_dostepne=tylko_dostepne,
        tytul=tytul,
        id_film=id_film,
        status_filtru=status_filtru,
    )


@router.get(
    "/egzemplarze/{kod_kreskowy}",
    response_model=EgzemplarzResponse,
    summary="Wyszukanie egzemplarza po kodzie kreskowym",
)
def pobierz_egzemplarz(
    kod_kreskowy: str, db: Session = Depends(get_db)
) -> EgzemplarzResponse:
    return movie_service.pobierz_egzemplarz(db, kod_kreskowy)


@router.patch(
    "/egzemplarze/{kod_kreskowy}/status",
    response_model=EgzemplarzStatusResponse,
    summary="Zmiana stanu technicznego nośnika",
    dependencies=[Depends(require_roles("PRACOWNIK", "MENEDZER", "ADMIN"))],
)
def zmien_status_egzemplarza(
    kod_kreskowy: str,
    payload: EgzemplarzStatusUpdate,
    db: Session = Depends(get_db),
) -> EgzemplarzStatusResponse:
    return movie_service.zmien_status_egzemplarza(db, kod_kreskowy, payload)


@router.delete(
    "/egzemplarze/{kod_kreskowy}",
    summary="Soft-delete egzemplarza",
    dependencies=[Depends(require_roles("MENEDZER", "ADMIN"))],
)
def usun_egzemplarz(
    kod_kreskowy: str, db: Session = Depends(get_db)
) -> dict[str, str]:
    return movie_service.usun_egzemplarz_soft(db, kod_kreskowy)
