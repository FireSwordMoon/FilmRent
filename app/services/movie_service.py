from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.catalog import Gatunek, KategoriaCenowa, Osoba, TypNosnika
from app.models.movie import Egzemplarz, Film, FilmGatunek, FilmOsoba
from app.schemas.movie import (
    EgzemplarzCreate,
    EgzemplarzCreatedResponse,
    EgzemplarzResponse,
    EgzemplarzStatusResponse,
    EgzemplarzStatusUpdate,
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


def oblicz_stawke_dobowa(film: Film, typ_nosnika: TypNosnika) -> Decimal:
    """Calculate daily rental rate from movie category rate and media multiplier."""
    raw = Decimal(film.kategoria.stawka_doba) * Decimal(typ_nosnika.mnoznik_ceny)
    return raw.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


# --- Słowniki i Cenniki ---


def lista_kategorii(db: Session) -> List[KategoriaCenowaResponse]:
    rows = (
        db.query(KategoriaCenowa)
        .filter(KategoriaCenowa.is_active.is_(True))
        .order_by(KategoriaCenowa.stawka_doba.desc())
        .all()
    )
    return [KategoriaCenowaResponse.model_validate(r) for r in rows]


def utworz_kategorie(
    db: Session, payload: KategoriaCenowaCreate
) -> KategoriaCenowaResponse:
    dup = (
        db.query(KategoriaCenowa)
        .filter(func.lower(KategoriaCenowa.nazwa) == payload.nazwa.lower())
        .first()
    )
    if dup:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Kategoria '{payload.nazwa}' już istnieje.",
        )
    kat = KategoriaCenowa(nazwa=payload.nazwa, stawka_doba=payload.stawka_doba)
    db.add(kat)
    db.commit()
    db.refresh(kat)
    return KategoriaCenowaResponse.model_validate(kat)


def aktualizuj_kategorie(
    db: Session, id_kategoria: int, payload: KategoriaCenowaUpdate
) -> KategoriaCenowaResponse:
    kat = (
        db.query(KategoriaCenowa)
        .filter(
            KategoriaCenowa.id_kategoria == id_kategoria,
            KategoriaCenowa.is_active.is_(True),
        )
        .first()
    )
    if not kat:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Kategoria cenowa nie istnieje.",
        )
    updates = payload.model_dump(exclude_unset=True)
    if "nazwa" in updates:
        dup = (
            db.query(KategoriaCenowa)
            .filter(
                func.lower(KategoriaCenowa.nazwa) == updates["nazwa"].lower(),
                KategoriaCenowa.id_kategoria != id_kategoria,
            )
            .first()
        )
        if dup:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Kategoria '{updates['nazwa']}' już istnieje.",
            )
    for k, v in updates.items():
        setattr(kat, k, v)
    db.commit()
    db.refresh(kat)
    return KategoriaCenowaResponse.model_validate(kat)


def usun_kategorie_soft(db: Session, id_kategoria: int) -> dict[str, str]:
    kat = (
        db.query(KategoriaCenowa)
        .filter(
            KategoriaCenowa.id_kategoria == id_kategoria,
            KategoriaCenowa.is_active.is_(True),
        )
        .first()
    )
    if not kat:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Kategoria cenowa nie istnieje.",
        )
    in_use = (
        db.query(Film)
        .filter(Film.id_kategoria == id_kategoria, Film.is_active.is_(True))
        .first()
    )
    if in_use:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Nie można usunąć kategorii przypisanej do aktywnych filmów.",
        )
    kat.is_active = False
    db.commit()
    return {"komunikat": f"Kategoria ID={id_kategoria} dezaktywowana."}


def lista_nosnikow(db: Session) -> List[TypNosnikaResponse]:
    rows = (
        db.query(TypNosnika)
        .filter(TypNosnika.is_active.is_(True))
        .order_by(TypNosnika.mnoznik_ceny.asc())
        .all()
    )
    return [TypNosnikaResponse.model_validate(r) for r in rows]


def utworz_nosnik(db: Session, payload: TypNosnikaCreate) -> TypNosnikaResponse:
    dup = (
        db.query(TypNosnika)
        .filter(func.lower(TypNosnika.nazwa) == payload.nazwa.lower())
        .first()
    )
    if dup:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Typ nośnika '{payload.nazwa}' już istnieje.",
        )
    typ = TypNosnika(nazwa=payload.nazwa, mnoznik_ceny=payload.mnoznik_ceny)
    db.add(typ)
    db.commit()
    db.refresh(typ)
    return TypNosnikaResponse.model_validate(typ)


def aktualizuj_nosnik(
    db: Session, id_typ_nosnika: int, payload: TypNosnikaUpdate
) -> TypNosnikaResponse:
    typ = (
        db.query(TypNosnika)
        .filter(
            TypNosnika.id_typ_nosnika == id_typ_nosnika,
            TypNosnika.is_active.is_(True),
        )
        .first()
    )
    if not typ:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Typ nośnika nie istnieje.",
        )
    updates = payload.model_dump(exclude_unset=True)
    if "nazwa" in updates:
        dup = (
            db.query(TypNosnika)
            .filter(
                func.lower(TypNosnika.nazwa) == updates["nazwa"].lower(),
                TypNosnika.id_typ_nosnika != id_typ_nosnika,
            )
            .first()
        )
        if dup:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Typ nośnika '{updates['nazwa']}' już istnieje.",
            )
    for k, v in updates.items():
        setattr(typ, k, v)
    db.commit()
    db.refresh(typ)
    return TypNosnikaResponse.model_validate(typ)


def usun_nosnik_soft(db: Session, id_typ_nosnika: int) -> dict[str, str]:
    typ = (
        db.query(TypNosnika)
        .filter(
            TypNosnika.id_typ_nosnika == id_typ_nosnika,
            TypNosnika.is_active.is_(True),
        )
        .first()
    )
    if not typ:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Typ nośnika nie istnieje.",
        )
    in_use = (
        db.query(Egzemplarz)
        .filter(
            Egzemplarz.id_typ_nosnika == id_typ_nosnika,
            Egzemplarz.is_active.is_(True),
        )
        .first()
    )
    if in_use:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Nie można usunąć typu nośnika powiązanego z aktywnymi egzemplarzami.",
        )
    typ.is_active = False
    db.commit()
    return {"komunikat": f"Typ nośnika ID={id_typ_nosnika} dezaktywowany."}


def lista_gatunkow(db: Session) -> List[GatunekResponse]:
    rows = (
        db.query(Gatunek)
        .filter(Gatunek.is_active.is_(True))
        .order_by(Gatunek.nazwa.asc())
        .all()
    )
    return [GatunekResponse.model_validate(r) for r in rows]


def utworz_gatunek(db: Session, payload: GatunekCreate) -> GatunekResponse:
    dup = (
        db.query(Gatunek)
        .filter(func.lower(Gatunek.nazwa) == payload.nazwa.lower())
        .first()
    )
    if dup:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Gatunek '{payload.nazwa}' już istnieje.",
        )
    gat = Gatunek(nazwa=payload.nazwa)
    db.add(gat)
    db.commit()
    db.refresh(gat)
    return GatunekResponse.model_validate(gat)


def usun_gatunek_soft(db: Session, id_gatunek: int) -> dict[str, str]:
    gat = (
        db.query(Gatunek)
        .filter(Gatunek.id_gatunek == id_gatunek, Gatunek.is_active.is_(True))
        .first()
    )
    if not gat:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Gatunek nie istnieje."
        )
    in_use = (
        db.query(FilmGatunek)
        .join(Film, FilmGatunek.id_film == Film.id_film)
        .filter(FilmGatunek.id_gatunek == id_gatunek, Film.is_active.is_(True))
        .first()
    )
    if in_use:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Nie można usunąć gatunku przypisanego do aktywnych filmów.",
        )
    gat.is_active = False
    db.commit()
    return {"komunikat": f"Gatunek ID={id_gatunek} dezaktywowany."}


def lista_osob(
    db: Session, szukaj: Optional[str] = None
) -> List[OsobaResponse]:
    query = db.query(Osoba).filter(Osoba.is_active.is_(True))
    if szukaj and szukaj.strip():
        term = f"%{szukaj.strip()}%"
        query = query.filter(
            or_(Osoba.imie.ilike(term), Osoba.nazwisko.ilike(term))
        )
    rows = query.order_by(Osoba.nazwisko.asc(), Osoba.imie.asc()).all()
    return [OsobaResponse.model_validate(r) for r in rows]


def utworz_osobe(db: Session, payload: OsobaCreate) -> OsobaResponse:
    dup = (
        db.query(Osoba)
        .filter(
            func.lower(Osoba.imie) == payload.imie.lower(),
            func.lower(Osoba.nazwisko) == payload.nazwisko.lower(),
            Osoba.is_active.is_(True),
        )
        .first()
    )
    if dup:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Osoba '{payload.imie} {payload.nazwisko}' już istnieje.",
        )
    osoba = Osoba(imie=payload.imie, nazwisko=payload.nazwisko)
    db.add(osoba)
    db.commit()
    db.refresh(osoba)
    return OsobaResponse.model_validate(osoba)


def aktualizuj_osobe(
    db: Session, id_osoba: int, payload: OsobaUpdate
) -> OsobaResponse:
    osoba = (
        db.query(Osoba)
        .filter(Osoba.id_osoba == id_osoba, Osoba.is_active.is_(True))
        .first()
    )
    if not osoba:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Osoba nie istnieje."
        )
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(osoba, k, v)
    db.commit()
    db.refresh(osoba)
    return OsobaResponse.model_validate(osoba)


def usun_osobe_soft(db: Session, id_osoba: int) -> dict[str, str]:
    osoba = (
        db.query(Osoba)
        .filter(Osoba.id_osoba == id_osoba, Osoba.is_active.is_(True))
        .first()
    )
    if not osoba:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Osoba nie istnieje."
        )
    in_use = (
        db.query(FilmOsoba)
        .join(Film, FilmOsoba.id_film == Film.id_film)
        .filter(FilmOsoba.id_osoba == id_osoba, Film.is_active.is_(True))
        .first()
    )
    if in_use:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Nie można usunąć osoby powiązanej z aktywnymi filmami.",
        )
    osoba.is_active = False
    db.commit()
    return {"komunikat": f"Osoba ID={id_osoba} dezaktywowana."}


# --- Katalog Filmów ---


def _validate_film_relations(
    db: Session,
    id_kategoria: Optional[int] = None,
    gatunki_ids: Optional[List[int]] = None,
    rezyserzy_ids: Optional[List[int]] = None,
    aktorzy_ids: Optional[List[int]] = None,
) -> None:
    if id_kategoria is not None:
        kat = (
            db.query(KategoriaCenowa)
            .filter(
                KategoriaCenowa.id_kategoria == id_kategoria,
                KategoriaCenowa.is_active.is_(True),
            )
            .first()
        )
        if not kat:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Kategoria cenowa nie istnieje lub jest nieaktywna.",
            )

    if gatunki_ids:
        found = {
            g.id_gatunek
            for g in db.query(Gatunek)
            .filter(Gatunek.id_gatunek.in_(gatunki_ids), Gatunek.is_active.is_(True))
            .all()
        }
        missing = [gid for gid in gatunki_ids if gid not in found]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Nie znaleziono aktywnych gatunków o ID: {missing}.",
            )

    person_ids = list(
        dict.fromkeys((rezyserzy_ids or []) + (aktorzy_ids or []))
    )
    if person_ids:
        found_people = {
            o.id_osoba
            for o in db.query(Osoba)
            .filter(Osoba.id_osoba.in_(person_ids), Osoba.is_active.is_(True))
            .all()
        }
        missing_people = [pid for pid in person_ids if pid not in found_people]
        if missing_people:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Nie znaleziono aktywnych osób o ID: {missing_people}.",
            )


def _build_film_summary(db: Session, film: Film) -> dict:
    gatunki = [g.nazwa for g in film.gatunki if g.is_active]
    film_osoby = (
        db.query(FilmOsoba, Osoba)
        .join(Osoba, FilmOsoba.id_osoba == Osoba.id_osoba)
        .filter(FilmOsoba.id_film == film.id_film, Osoba.is_active.is_(True))
        .all()
    )
    rezyserzy = [
        f"{osoba.imie} {osoba.nazwisko}"
        for rel, osoba in film_osoby
        if rel.rola in ("REŻYSER", "REZYSER")
    ]
    aktorzy = [
        f"{osoba.imie} {osoba.nazwisko}"
        for rel, osoba in film_osoby
        if rel.rola == "AKTOR"
    ]
    aktywne_egz = [e for e in film.egzemplarze if e.is_active]
    dostepne_egz = sum(1 for e in aktywne_egz if e.status == "DOSTEPNY")
    return {
        "id_film": film.id_film,
        "tytul": film.tytul,
        "rok_premiery": film.rok_premiery,
        "kategoria": film.kategoria.nazwa,
        "stawka_bazowa": Decimal(film.kategoria.stawka_doba).quantize(Decimal("0.01")),
        "gatunki": gatunki,
        "rezyserzy": rezyserzy,
        "aktorzy": aktorzy,
        "liczba_egzemplarzy": len(aktywne_egz),
        "dostepne_egzemplarze": dostepne_egz,
    }


def lista_filmow(
    db: Session,
    tytul: Optional[str] = None,
    gatunek: Optional[str] = None,
    rezyser: Optional[str] = None,
    rok_od: Optional[int] = None,
    rok_do: Optional[int] = None,
    tylko_dostepne: bool = False,
) -> List[FilmListItemResponse]:
    """Search and list movies in the catalog with filters."""
    if rok_od is not None and rok_do is not None and rok_od > rok_do:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="'rok_od' nie może być większy niż 'rok_do'.",
        )

    query = db.query(Film).filter(Film.is_active.is_(True))
    if tytul and tytul.strip():
        query = query.filter(Film.tytul.ilike(f"%{tytul.strip()}%"))
    if rok_od is not None:
        query = query.filter(Film.rok_premiery >= rok_od)
    if rok_do is not None:
        query = query.filter(Film.rok_premiery <= rok_do)
    if gatunek and gatunek.strip():
        query = (
            query.join(FilmGatunek, Film.id_film == FilmGatunek.id_film)
            .join(Gatunek, FilmGatunek.id_gatunek == Gatunek.id_gatunek)
            .filter(func.lower(Gatunek.nazwa) == gatunek.strip().lower())
        )
    if rezyser and rezyser.strip():
        term = f"%{rezyser.strip().lower()}%"
        query = (
            query.join(FilmOsoba, Film.id_film == FilmOsoba.id_film)
            .join(Osoba, FilmOsoba.id_osoba == Osoba.id_osoba)
            .filter(
                FilmOsoba.rola.in_(["REŻYSER", "REZYSER"]),
                func.lower(Osoba.imie + " " + Osoba.nazwisko).like(term),
            )
        )

    filmy = query.distinct().order_by(Film.tytul.asc()).all()
    results: List[FilmListItemResponse] = []
    for f in filmy:
        summary = _build_film_summary(db, f)
        if tylko_dostepne and summary["dostepne_egzemplarze"] == 0:
            continue
        results.append(FilmListItemResponse(**summary))
    return results


def pobierz_film(db: Session, id_film: int) -> FilmDetailResponse:
    """Return full details and physical copies for a single movie."""
    film = (
        db.query(Film)
        .filter(Film.id_film == id_film, Film.is_active.is_(True))
        .first()
    )
    if not film:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Film nie istnieje."
        )
    summary = _build_film_summary(db, film)
    egzemplarze = [
        EgzemplarzResponse(
            id_egzemplarz=e.id_egzemplarz,
            id_film=e.id_film,
            kod_kreskowy=e.kod_kreskowy,
            status=e.status,
            tytul_filmu=film.tytul,
            typ_nosnika=e.typ_nosnika.nazwa,
            stawka_dobowa_brutto=oblicz_stawke_dobowa(film, e.typ_nosnika),
        )
        for e in film.egzemplarze
        if e.is_active
    ]
    return FilmDetailResponse(**summary, egzemplarze=egzemplarze)


def dodaj_film(db: Session, payload: FilmCreate) -> FilmCreatedResponse:
    """Add a movie along with validated genre and cast/director associations."""
    _validate_film_relations(
        db,
        id_kategoria=payload.id_kategoria,
        gatunki_ids=payload.gatunki_ids,
        rezyserzy_ids=payload.rezyserzy_ids,
        aktorzy_ids=payload.aktorzy_ids,
    )

    film = Film(
        tytul=payload.tytul,
        rok_premiery=payload.rok_premiery,
        id_kategoria=payload.id_kategoria,
    )
    db.add(film)
    db.flush()

    for gid in payload.gatunki_ids:
        db.add(FilmGatunek(id_film=film.id_film, id_gatunek=gid))
    for rid in payload.rezyserzy_ids:
        db.add(FilmOsoba(id_film=film.id_film, id_osoba=rid, rola="REŻYSER"))
    for aid in payload.aktorzy_ids:
        db.add(FilmOsoba(id_film=film.id_film, id_osoba=aid, rola="AKTOR"))

    try:
        db.commit()
        db.refresh(film)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Błąd integralności relacji filmu.",
        )

    return FilmCreatedResponse(
        id_film=film.id_film,
        tytul=film.tytul,
        komunikat="Film dodany.",
    )


def aktualizuj_film(
    db: Session, id_film: int, payload: FilmUpdate
) -> FilmDetailResponse:
    """Update movie metadata and optionally replace genre/person associations."""
    film = (
        db.query(Film)
        .filter(Film.id_film == id_film, Film.is_active.is_(True))
        .first()
    )
    if not film:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Film nie istnieje."
        )

    _validate_film_relations(
        db,
        id_kategoria=payload.id_kategoria,
        gatunki_ids=payload.gatunki_ids,
        rezyserzy_ids=payload.rezyserzy_ids,
        aktorzy_ids=payload.aktorzy_ids,
    )

    if payload.tytul is not None:
        film.tytul = payload.tytul
    if payload.rok_premiery is not None:
        film.rok_premiery = payload.rok_premiery
    if payload.id_kategoria is not None:
        film.id_kategoria = payload.id_kategoria

    if payload.gatunki_ids is not None:
        db.query(FilmGatunek).filter(FilmGatunek.id_film == id_film).delete()
        for gid in payload.gatunki_ids:
            db.add(FilmGatunek(id_film=id_film, id_gatunek=gid))

    if payload.rezyserzy_ids is not None:
        db.query(FilmOsoba).filter(
            FilmOsoba.id_film == id_film,
            FilmOsoba.rola.in_(["REŻYSER", "REZYSER"]),
        ).delete(synchronize_session=False)
        for rid in payload.rezyserzy_ids:
            db.add(FilmOsoba(id_film=id_film, id_osoba=rid, rola="REŻYSER"))

    if payload.aktorzy_ids is not None:
        db.query(FilmOsoba).filter(
            FilmOsoba.id_film == id_film,
            FilmOsoba.rola == "AKTOR",
        ).delete(synchronize_session=False)
        for aid in payload.aktorzy_ids:
            db.add(FilmOsoba(id_film=id_film, id_osoba=aid, rola="AKTOR"))

    db.commit()
    db.refresh(film)
    return pobierz_film(db, id_film)


def usun_film_soft(db: Session, id_film: int) -> dict[str, str]:
    """Soft-delete a movie and its idle copies if none are rented or reserved."""
    film = (
        db.query(Film)
        .filter(Film.id_film == id_film, Film.is_active.is_(True))
        .first()
    )
    if not film:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Film nie istnieje."
        )
    if any(
        e.is_active and e.status in ("WYPOZYCZONY", "ZAREZERWOWANY")
        for e in film.egzemplarze
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Film posiada wypożyczone lub zarezerwowane egzemplarze.",
        )

    film.is_active = False
    for e in film.egzemplarze:
        if e.is_active:
            e.is_active = False
    db.commit()
    return {"komunikat": f"Film ID={id_film} dezaktywowany."}


# --- Egzemplarze ---


def dodaj_egzemplarz(
    db: Session, payload: EgzemplarzCreate
) -> EgzemplarzCreatedResponse:
    """Register a new physical copy of a movie."""
    film = (
        db.query(Film)
        .filter(Film.id_film == payload.id_film, Film.is_active.is_(True))
        .first()
    )
    if not film:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Film nie istnieje lub jest nieaktywny.",
        )

    typ = (
        db.query(TypNosnika)
        .filter(
            TypNosnika.id_typ_nosnika == payload.id_typ_nosnika,
            TypNosnika.is_active.is_(True),
        )
        .first()
    )
    if not typ:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Typ nośnika nie istnieje lub jest nieaktywny.",
        )

    dup = (
        db.query(Egzemplarz)
        .filter(Egzemplarz.kod_kreskowy == payload.kod_kreskowy)
        .first()
    )
    if dup:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Kod kreskowy '{payload.kod_kreskowy}' już istnieje.",
        )

    egz = Egzemplarz(
        id_film=payload.id_film,
        id_typ_nosnika=payload.id_typ_nosnika,
        kod_kreskowy=payload.kod_kreskowy,
        status="DOSTEPNY",
    )
    try:
        db.add(egz)
        db.commit()
        db.refresh(egz)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplikat kodu kreskowego lub błędne ID filmu/nośnika.",
        )

    return EgzemplarzCreatedResponse(
        id_egzemplarz=egz.id_egzemplarz,
        kod_kreskowy=egz.kod_kreskowy,
        status=egz.status,
    )


def lista_egzemplarzy(
    db: Session,
    tylko_dostepne: bool = False,
    tytul: Optional[str] = None,
    id_film: Optional[int] = None,
    status_filtru: Optional[str] = None,
) -> List[EgzemplarzResponse]:
    """Query active movie copies with optional filters."""
    query = (
        db.query(Egzemplarz)
        .join(Film)
        .join(TypNosnika)
        .filter(Egzemplarz.is_active.is_(True), Film.is_active.is_(True))
    )
    if tylko_dostepne:
        query = query.filter(Egzemplarz.status == "DOSTEPNY")
    if status_filtru:
        query = query.filter(Egzemplarz.status == status_filtru.strip().upper())
    if id_film is not None:
        query = query.filter(Egzemplarz.id_film == id_film)
    if tytul and tytul.strip():
        query = query.filter(Film.tytul.ilike(f"%{tytul.strip()}%"))

    return [
        EgzemplarzResponse(
            id_egzemplarz=e.id_egzemplarz,
            id_film=e.id_film,
            kod_kreskowy=e.kod_kreskowy,
            status=e.status,
            tytul_filmu=e.film.tytul,
            typ_nosnika=e.typ_nosnika.nazwa,
            stawka_dobowa_brutto=oblicz_stawke_dobowa(e.film, e.typ_nosnika),
        )
        for e in query.order_by(Egzemplarz.id_egzemplarz.asc()).all()
    ]


def pobierz_egzemplarz(db: Session, kod_kreskowy: str) -> EgzemplarzResponse:
    """Retrieve a single active copy by barcode."""
    egz = (
        db.query(Egzemplarz)
        .filter(
            Egzemplarz.kod_kreskowy == kod_kreskowy.strip().upper(),
            Egzemplarz.is_active.is_(True),
        )
        .first()
    )
    if not egz:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Egzemplarz nie istnieje."
        )
    return EgzemplarzResponse(
        id_egzemplarz=egz.id_egzemplarz,
        id_film=egz.id_film,
        kod_kreskowy=egz.kod_kreskowy,
        status=egz.status,
        tytul_filmu=egz.film.tytul,
        typ_nosnika=egz.typ_nosnika.nazwa,
        stawka_dobowa_brutto=oblicz_stawke_dobowa(egz.film, egz.typ_nosnika),
    )


def zmien_status_egzemplarza(
    db: Session, kod_kreskowy: str, payload: EgzemplarzStatusUpdate
) -> EgzemplarzStatusResponse:
    """Update technical status of a copy while guarding transaction states."""
    egz = (
        db.query(Egzemplarz)
        .filter(
            Egzemplarz.kod_kreskowy == kod_kreskowy.strip().upper(),
            Egzemplarz.is_active.is_(True),
        )
        .first()
    )
    if not egz:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Egzemplarz nie istnieje."
        )
    if egz.status == "WYPOZYCZONY" and payload.status != "WYPOZYCZONY":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Wypożyczony nośnik można zwrócić wyłącznie przez /api/v1/transakcje/zwrot.",
        )
    if payload.status == "WYPOZYCZONY" and egz.status != "WYPOZYCZONY":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Wypożyczenie wymaga użycia /api/v1/transakcje/wypozyczenie.",
        )

    egz.status = payload.status
    db.commit()
    return EgzemplarzStatusResponse(
        kod_kreskowy=egz.kod_kreskowy,
        nowy_status=egz.status,
    )


def usun_egzemplarz_soft(db: Session, kod_kreskowy: str) -> dict[str, str]:
    """Soft-delete a physical copy if not currently rented or reserved."""
    egz = (
        db.query(Egzemplarz)
        .filter(
            Egzemplarz.kod_kreskowy == kod_kreskowy.strip().upper(),
            Egzemplarz.is_active.is_(True),
        )
        .first()
    )
    if not egz:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Egzemplarz nie istnieje."
        )
    if egz.status in ("WYPOZYCZONY", "ZAREZERWOWANY"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Nie można usunąć egzemplarza o statusie: {egz.status}.",
        )
    egz.is_active = False
    db.commit()
    return {"komunikat": f"Egzemplarz '{egz.kod_kreskowy}' dezaktywowany."}
