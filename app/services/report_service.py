from datetime import date
from decimal import Decimal
from typing import Optional
from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.catalog import Gatunek, Osoba, TypNosnika
from app.models.movie import Egzemplarz, Film, FilmGatunek, FilmOsoba
from app.models.rental import OplataKarna, Wypozyczenie
from app.schemas.report import (
    RaportPozycja,
    RaportResponse,
    RaportZaleglosciResponse,
    ZaleglePozycja,
)


def generuj_raport_popularnosci(
    db: Session,
    data_od: Optional[date] = None,
    data_do: Optional[date] = None,
    gatunek: Optional[str] = None,
    typ_nosnika: Optional[str] = None,
    rezyser: Optional[str] = None,
    min_wypozyczen: int = 1,
) -> RaportResponse:
    """Transaction T3: Generate movie popularity and revenue ranking report (with 1:1 penalties)."""
    if data_od and data_do and data_od > data_do:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="'data_od' nie może być późniejsza niż 'data_do'.",
        )

    full_name_expr = Osoba.imie + " " + Osoba.nazwisko

    rezyser_subq = (
        db.query(
            FilmOsoba.id_film.label("id_film"),
            func.string_agg(full_name_expr, ", ").label("rezyser"),
        )
        .join(Osoba, FilmOsoba.id_osoba == Osoba.id_osoba)
        .filter(FilmOsoba.rola.in_(["REŻYSER", "REZYSER"]))
        .group_by(FilmOsoba.id_film)
        .subquery()
    )

    rental_count_expr = func.count(func.distinct(Wypozyczenie.id_wypozyczenie))

    query = (
        db.query(
            Film.id_film.label("id_film"),
            Film.tytul.label("tytul"),
            func.coalesce(rezyser_subq.c.rezyser, "Nieznany").label("rezyser"),
            rental_count_expr.label("liczba_wypozyczen"),
            func.coalesce(func.sum(Wypozyczenie.koszt_stawka), Decimal("0.00")).label(
                "przychod_podstawowy"
            ),
            func.coalesce(func.sum(OplataKarna.kwota), Decimal("0.00")).label(
                "przychod_kary"
            ),
        )
        .join(Egzemplarz, Wypozyczenie.id_egzemplarz == Egzemplarz.id_egzemplarz)
        .join(Film, Egzemplarz.id_film == Film.id_film)
        .join(TypNosnika, Egzemplarz.id_typ_nosnika == TypNosnika.id_typ_nosnika)
        .outerjoin(
            OplataKarna,
            (Wypozyczenie.id_wypozyczenie == OplataKarna.id_wypozyczenie)
            & (OplataKarna.is_active.is_(True)),
        )
        .outerjoin(rezyser_subq, Film.id_film == rezyser_subq.c.id_film)
        .filter(Wypozyczenie.is_active.is_(True))
    )

    if data_od:
        query = query.filter(Wypozyczenie.data_wypozyczenia >= data_od)
    if data_do:
        query = query.filter(Wypozyczenie.data_wypozyczenia <= data_do)
    if typ_nosnika and typ_nosnika.strip():
        query = query.filter(
            func.lower(TypNosnika.nazwa) == typ_nosnika.strip().lower()
        )
    if rezyser and rezyser.strip():
        query = query.filter(
            func.lower(rezyser_subq.c.rezyser).contains(rezyser.strip().lower())
        )
    if gatunek and gatunek.strip():
        query = (
            query.join(FilmGatunek, Film.id_film == FilmGatunek.id_film)
            .join(Gatunek, FilmGatunek.id_gatunek == Gatunek.id_gatunek)
            .filter(func.lower(Gatunek.nazwa) == gatunek.strip().lower())
        )

    wyniki = (
        query.group_by(Film.id_film, Film.tytul, rezyser_subq.c.rezyser)
        .having(rental_count_expr >= min_wypozyczen)
        .order_by(rental_count_expr.desc(), Film.tytul.asc())
        .all()
    )

    ranking: list[RaportPozycja] = []
    suma_wyp = 0
    suma_przych = Decimal("0.00")

    for row in wyniki:
        podstawowy = Decimal(row.przychod_podstawowy).quantize(Decimal("0.01"))
        kary = Decimal(row.przychod_kary).quantize(Decimal("0.01"))
        laczny = (podstawowy + kary).quantize(Decimal("0.01"))
        suma_wyp += row.liczba_wypozyczen
        suma_przych += laczny
        ranking.append(
            RaportPozycja(
                id_film=row.id_film,
                tytul=row.tytul,
                rezyser=row.rezyser,
                liczba_wypozyczen=row.liczba_wypozyczen,
                przychod_podstawowy=podstawowy,
                przychod_kary=kary,
                laczny_przychod=laczny,
            )
        )

    return RaportResponse(
        data_od=data_od,
        data_do=data_do,
        filtr_gatunek=gatunek,
        filtr_nosnik=typ_nosnika,
        filtr_rezyser=rezyser,
        min_wypozyczen=min_wypozyczen,
        suma_wypozyczen=suma_wyp,
        suma_przychodow=suma_przych.quantize(Decimal("0.01")),
        ranking=ranking,
    )


def generuj_raport_zaleglosci(db: Session) -> RaportZaleglosciResponse:
    """Return manager monitoring report of overdue active rentals and unpaid penalties."""
    dzis = date.today()
    rows = (
        db.query(Wypozyczenie)
        .outerjoin(
            OplataKarna,
            Wypozyczenie.id_wypozyczenie == OplataKarna.id_wypozyczenie,
        )
        .filter(
            Wypozyczenie.is_active.is_(True),
            (
                ((Wypozyczenie.data_zwrotu.is_(None)) & (Wypozyczenie.planowana_data < dzis))
                | (
                    (OplataKarna.id_kara.isnot(None))
                    & (OplataKarna.is_active.is_(True))
                    & (OplataKarna.is_paid.is_(False))
                )
            ),
        )
        .order_by(Wypozyczenie.planowana_data.asc())
        .all()
    )

    pozycje: list[ZaleglePozycja] = []
    liczba_przetrzymanych = 0
    liczba_nieoplaconych = 0
    suma_nieoplaconych = Decimal("0.00")

    for w in rows:
        is_overdue_active = w.data_zwrotu is None and w.planowana_data < dzis
        if is_overdue_active:
            liczba_przetrzymanych += 1
            dni_po = (dzis - w.planowana_data).days
        elif w.data_zwrotu is not None:
            dni_po = max(0, (w.data_zwrotu - w.planowana_data).days)
        else:
            dni_po = 0

        kara = w.oplata_karna if w.oplata_karna and w.oplata_karna.is_active else None
        kwota_kary = (
            Decimal(kara.kwota).quantize(Decimal("0.01"))
            if kara
            else Decimal("0.00")
        )
        kara_oplacona = kara.is_paid if kara else True
        if kara and not kara.is_paid:
            liczba_nieoplaconych += 1
            suma_nieoplaconych += kwota_kary

        pozycje.append(
            ZaleglePozycja(
                id_wypozyczenie=w.id_wypozyczenie,
                id_klient=w.id_klient,
                klient_nazwa=f"{w.klient.imie} {w.klient.nazwisko}",
                email=w.klient.email,
                kod_kreskowy=w.egzemplarz.kod_kreskowy,
                tytul_filmu=w.egzemplarz.film.tytul,
                data_wypozyczenia=w.data_wypozyczenia,
                planowana_data=w.planowana_data,
                data_zwrotu=w.data_zwrotu,
                dni_po_terminie=dni_po,
                id_kara=kara.id_kara if kara else None,
                kwota_kary=kwota_kary,
                kara_oplacona=kara_oplacona,
            )
        )

    return RaportZaleglosciResponse(
        liczba_przetrzymanych_aktywnych=liczba_przetrzymanych,
        liczba_nieoplaconych_kar=liczba_nieoplaconych,
        laczna_kwota_nieoplaconych_kar=suma_nieoplaconych.quantize(Decimal("0.01")),
        pozycje=pozycje,
    )
