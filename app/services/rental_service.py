from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.client import Klient
from app.models.movie import Egzemplarz
from app.models.rental import OplataKarna, Wypozyczenie
from app.schemas.rental import (
    OplataKarnaResponse,
    OplataKarnaZaplacResponse,
    RezerwacjaResponse,
    WypozyczenieCreate,
    WypozyczenieListItem,
    WypozyczenieResponse,
    ZwrotRequest,
    ZwrotResponse,
)
from app.services.movie_service import oblicz_stawke_dobowa

PENALTY_MULTIPLIER = settings.PENALTY_MULTIPLIER


def lista_wypozyczen(
    db: Session,
    tylko_aktywne: bool = False,
    tylko_przetrzymane: bool = False,
    id_klient: Optional[int] = None,
) -> List[WypozyczenieListItem]:
    """List rental transactions with optional active/overdue/client filters."""
    query = db.query(Wypozyczenie).filter(Wypozyczenie.is_active.is_(True))
    dzis = date.today()
    if tylko_aktywne or tylko_przetrzymane:
        query = query.filter(Wypozyczenie.data_zwrotu.is_(None))
    if tylko_przetrzymane:
        query = query.filter(Wypozyczenie.planowana_data < dzis)
    if id_klient is not None:
        query = query.filter(Wypozyczenie.id_klient == id_klient)

    rows = query.order_by(Wypozyczenie.id_wypozyczenie.desc()).all()
    return [
        WypozyczenieListItem(
            id_wypozyczenie=w.id_wypozyczenie,
            id_klient=w.id_klient,
            klient_nazwa=f"{w.klient.imie} {w.klient.nazwisko}",
            id_egzemplarz=w.id_egzemplarz,
            kod_kreskowy=w.egzemplarz.kod_kreskowy,
            tytul_filmu=w.egzemplarz.film.tytul,
            data_wypozyczenia=w.data_wypozyczenia,
            planowana_data=w.planowana_data,
            data_zwrotu=w.data_zwrotu,
            koszt_stawka=Decimal(w.koszt_stawka).quantize(Decimal("0.01")),
            oplata_karna=w.kwota_kary.quantize(Decimal("0.01")),
            kara_oplacona=(
                w.oplata_karna.is_paid
                if w.oplata_karna and w.oplata_karna.is_active
                else None
            ),
            czy_przetrzymane=(w.data_zwrotu is None and w.planowana_data < dzis),
        )
        for w in rows
    ]


def wykonaj_wypozyczenie(
    db: Session, payload: WypozyczenieCreate
) -> WypozyczenieResponse:
    """Transaction T1: Validate client limits/penalties, lock copy, and register rental."""
    try:
        klient = (
            db.query(Klient)
            .filter(
                Klient.id_klient == payload.id_klient,
                Klient.is_active.is_(True),
            )
            .with_for_update()
            .first()
        )
        if not klient:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Klient nie istnieje lub konto jest nieaktywne.",
            )
        if klient.czy_zablokowany:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Konto klienta jest zablokowane.",
            )

        nieoplacone_kary = (
            db.query(OplataKarna)
            .join(Wypozyczenie, OplataKarna.id_wypozyczenie == Wypozyczenie.id_wypozyczenie)
            .filter(
                Wypozyczenie.id_klient == klient.id_klient,
                Wypozyczenie.is_active.is_(True),
                OplataKarna.is_active.is_(True),
                OplataKarna.is_paid.is_(False),
            )
            .all()
        )
        if nieoplacone_kary:
            suma_zaleglosci = sum(
                (Decimal(k.kwota) for k in nieoplacone_kary),
                Decimal("0.00"),
            ).quantize(Decimal("0.01"))
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Klient posiada nieopłacone kary ({len(nieoplacone_kary)}, "
                    f"łącznie {suma_zaleglosci} PLN)."
                ),
            )

        aktywne = (
            db.query(Wypozyczenie)
            .filter(
                Wypozyczenie.id_klient == klient.id_klient,
                Wypozyczenie.data_zwrotu.is_(None),
                Wypozyczenie.is_active.is_(True),
            )
            .all()
        )
        if len(aktywne) >= klient.limit_wypozyczen:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Klient osiągnął limit wypożyczeń "
                    f"({len(aktywne)}/{klient.limit_wypozyczen})."
                ),
            )

        przetrzymane = [w for w in aktywne if w.planowana_data < date.today()]
        if przetrzymane:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Klient posiada przetrzymane nośniki po terminie "
                    f"({len(przetrzymane)})."
                ),
            )

        egzemplarz = (
            db.query(Egzemplarz)
            .filter(
                Egzemplarz.kod_kreskowy == payload.kod_kreskowy,
                Egzemplarz.is_active.is_(True),
            )
            .with_for_update()
            .first()
        )
        if not egzemplarz:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Nie znaleziono nośnika '{payload.kod_kreskowy}'.",
            )
        allowed_statuses = (
            {"DOSTEPNY", "ZAREZERWOWANY"} if payload.z_rezerwacji else {"DOSTEPNY"}
        )
        if egzemplarz.status not in allowed_statuses:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Nośnik niedostępny (status: {egzemplarz.status}).",
            )

        stawka_dobowa = oblicz_stawke_dobowa(egzemplarz.film, egzemplarz.typ_nosnika)
        koszt_calkowity = (stawka_dobowa * Decimal(payload.liczba_dni)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        dzis = date.today()
        planowany_zwrot = dzis + timedelta(days=payload.liczba_dni)

        nowe = Wypozyczenie(
            id_egzemplarz=egzemplarz.id_egzemplarz,
            id_klient=klient.id_klient,
            data_wypozyczenia=dzis,
            planowana_data=planowany_zwrot,
            koszt_stawka=koszt_calkowity,
        )
        egzemplarz.status = "WYPOZYCZONY"
        db.add(nowe)
        db.commit()
        db.refresh(nowe)

        return WypozyczenieResponse(
            id_wypozyczenie=nowe.id_wypozyczenie,
            id_klient=klient.id_klient,
            id_egzemplarz=egzemplarz.id_egzemplarz,
            kod_kreskowy=egzemplarz.kod_kreskowy,
            tytul_filmu=egzemplarz.film.tytul,
            data_wypozyczenia=nowe.data_wypozyczenia,
            planowana_data=nowe.planowana_data,
            data_zwrotu=None,
            koszt_stawka=nowe.koszt_stawka,
            oplata_karna=Decimal("0.00"),
            komunikat="Wypożyczenie zarejestrowane pomyślnie.",
        )
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Błąd transakcji: {str(exc)}",
        )


def wykonaj_zwrot(db: Session, payload: ZwrotRequest) -> ZwrotResponse:
    """Transaction T2: Return copy, record 1:1 OplataKarna if overdue, and restore status."""
    try:
        query = db.query(Wypozyczenie).filter(
            Wypozyczenie.data_zwrotu.is_(None),
            Wypozyczenie.is_active.is_(True),
        )
        if payload.id_wypozyczenie:
            query = query.filter(
                Wypozyczenie.id_wypozyczenie == payload.id_wypozyczenie
            )
        else:
            query = query.join(Egzemplarz).filter(
                Egzemplarz.kod_kreskowy == payload.kod_kreskowy
            )

        wyp = query.with_for_update().first()
        if not wyp:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Nie znaleziono aktywnego wypożyczenia.",
            )
        if payload.faktyczna_data_zwrotu < wyp.data_wypozyczenia:
            raise HTTPException(
                status_code=422,
                detail="Data zwrotu wcześniejsza niż data wypożyczenia.",
            )

        egz = (
            db.query(Egzemplarz)
            .filter(Egzemplarz.id_egzemplarz == wyp.id_egzemplarz)
            .with_for_update()
            .first()
        )
        dni_opoznienia = max(
            0, (payload.faktyczna_data_zwrotu - wyp.planowana_data).days
        )
        kwota_kary = Decimal("0.00")
        kara_obj: Optional[OplataKarna] = None

        if dni_opoznienia > 0:
            stawka_dobowa = oblicz_stawke_dobowa(egz.film, egz.typ_nosnika)
            kwota_kary = (
                stawka_dobowa * PENALTY_MULTIPLIER * Decimal(dni_opoznienia)
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            kara_obj = OplataKarna(
                id_wypozyczenie=wyp.id_wypozyczenie,
                kwota=kwota_kary,
                is_paid=False,
            )
            db.add(kara_obj)

        wyp.data_zwrotu = payload.faktyczna_data_zwrotu
        nowy_status = "USZKODZONY" if payload.czy_uszkodzony else "DOSTEPNY"
        egz.status = nowy_status
        db.commit()
        db.refresh(wyp)
        if kara_obj is not None:
            db.refresh(kara_obj)

        return ZwrotResponse(
            id_wypozyczenie=wyp.id_wypozyczenie,
            kod_kreskowy=egz.kod_kreskowy,
            tytul_filmu=egz.film.tytul,
            planowana_data=wyp.planowana_data,
            data_zwrotu=wyp.data_zwrotu,
            dni_opoznienia=dni_opoznienia,
            koszt_podstawowy=Decimal(wyp.koszt_stawka).quantize(Decimal("0.01")),
            id_kara=kara_obj.id_kara if kara_obj else None,
            oplata_karna=kwota_kary,
            kara_oplacona=kara_obj.is_paid if kara_obj else None,
            do_zaplaty_razem=(Decimal(wyp.koszt_stawka) + kwota_kary).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            ),
            nowy_status_nosnika=nowy_status,
        )
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Błąd transakcji zwrotu: {str(exc)}",
        )


def rezerwuj_egzemplarz(db: Session, kod_kreskowy: str) -> RezerwacjaResponse:
    """Reserve an available movie copy by barcode."""
    egz = (
        db.query(Egzemplarz)
        .filter(
            Egzemplarz.kod_kreskowy == kod_kreskowy.strip().upper(),
            Egzemplarz.is_active.is_(True),
        )
        .with_for_update()
        .first()
    )
    if not egz:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Egzemplarz nie istnieje."
        )
    if egz.status != "DOSTEPNY":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Nie można zarezerwować nośnika o statusie: {egz.status}.",
        )
    egz.status = "ZAREZERWOWANY"
    db.commit()
    return RezerwacjaResponse(
        kod_kreskowy=egz.kod_kreskowy,
        status=egz.status,
        komunikat="Nośnik zarezerwowany.",
    )


def anuluj_rezerwacje(db: Session, kod_kreskowy: str) -> RezerwacjaResponse:
    """Cancel a copy reservation and restore status to DOSTEPNY."""
    egz = (
        db.query(Egzemplarz)
        .filter(
            Egzemplarz.kod_kreskowy == kod_kreskowy.strip().upper(),
            Egzemplarz.is_active.is_(True),
        )
        .with_for_update()
        .first()
    )
    if not egz:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Egzemplarz nie istnieje."
        )
    if egz.status != "ZAREZERWOWANY":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Nośnik nie jest zarezerwowany (status: {egz.status}).",
        )
    egz.status = "DOSTEPNY"
    db.commit()
    return RezerwacjaResponse(
        kod_kreskowy=egz.kod_kreskowy,
        status=egz.status,
        komunikat="Rezerwacja anulowana; nośnik ponownie dostępny.",
    )


def lista_kar(
    db: Session,
    tylko_nieoplacone: bool = False,
    id_klient: Optional[int] = None,
) -> List[OplataKarnaResponse]:
    """List penalty records (1:1 with rentals)."""
    query = (
        db.query(OplataKarna)
        .join(Wypozyczenie, OplataKarna.id_wypozyczenie == Wypozyczenie.id_wypozyczenie)
        .filter(OplataKarna.is_active.is_(True), Wypozyczenie.is_active.is_(True))
    )
    if tylko_nieoplacone:
        query = query.filter(OplataKarna.is_paid.is_(False))
    if id_klient is not None:
        query = query.filter(Wypozyczenie.id_klient == id_klient)

    kary = query.order_by(OplataKarna.id_kara.desc()).all()
    return [
        OplataKarnaResponse(
            id_kara=k.id_kara,
            id_wypozyczenie=k.id_wypozyczenie,
            id_klient=k.wypozyczenie.id_klient,
            klient_nazwa=f"{k.wypozyczenie.klient.imie} {k.wypozyczenie.klient.nazwisko}",
            kod_kreskowy=k.wypozyczenie.egzemplarz.kod_kreskowy,
            tytul_filmu=k.wypozyczenie.egzemplarz.film.tytul,
            kwota=Decimal(k.kwota).quantize(Decimal("0.01")),
            is_paid=k.is_paid,
        )
        for k in kary
    ]


def oplac_kare(db: Session, id_kara: int) -> OplataKarnaZaplacResponse:
    """Mark an unpaid late-return penalty as paid."""
    kara = (
        db.query(OplataKarna)
        .filter(OplataKarna.id_kara == id_kara, OplataKarna.is_active.is_(True))
        .with_for_update()
        .first()
    )
    if not kara:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Opłata karna nie istnieje.",
        )
    if kara.is_paid:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Opłata karna została już opłacona.",
        )

    kara.is_paid = True
    db.commit()
    db.refresh(kara)
    return OplataKarnaZaplacResponse(
        id_kara=kara.id_kara,
        id_wypozyczenie=kara.id_wypozyczenie,
        kwota=Decimal(kara.kwota).quantize(Decimal("0.01")),
        is_paid=kara.is_paid,
        komunikat="Opłata karna została uregulowana.",
    )
