from datetime import date
from decimal import Decimal
from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.client import Klient
from app.models.rental import Wypozyczenie
from app.schemas.client import KlientCreate, KlientResponse, KlientUpdate
from app.schemas.rental import WypozyczenieListItem


def _to_klient_response(klient: Klient) -> KlientResponse:
    aktywne = sum(
        1 for w in klient.wypozyczenia if w.data_zwrotu is None and w.is_active
    )
    nieoplacone_kary = [
        w.oplata_karna
        for w in klient.wypozyczenia
        if w.is_active
        and w.oplata_karna is not None
        and w.oplata_karna.is_active
        and not w.oplata_karna.is_paid
    ]
    kwota_kar = sum(
        (Decimal(k.kwota) for k in nieoplacone_kary),
        Decimal("0.00"),
    ).quantize(Decimal("0.01"))

    item = KlientResponse.model_validate(klient)
    item.aktywne_wypozyczenia = aktywne
    item.nieoplacone_kary_liczba = len(nieoplacone_kary)
    item.nieoplacone_kary_kwota = kwota_kar
    return item


def utworz_klienta(db: Session, payload: KlientCreate) -> KlientResponse:
    """Create a new rental customer."""
    existing = db.query(Klient).filter(Klient.email == payload.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Klient o podanym adresie e-mail już istnieje.",
        )

    nowy = Klient(**payload.model_dump())
    try:
        db.add(nowy)
        db.commit()
        db.refresh(nowy)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Klient o podanym adresie e-mail już istnieje.",
        )
    return _to_klient_response(nowy)


def lista_klientow(
    db: Session, szukaj: Optional[str] = None
) -> List[KlientResponse]:
    """Return active customers with optional search by name or email."""
    query = db.query(Klient).filter(Klient.is_active.is_(True))
    if szukaj and szukaj.strip():
        term = f"%{szukaj.strip()}%"
        query = query.filter(
            or_(
                Klient.imie.ilike(term),
                Klient.nazwisko.ilike(term),
                Klient.email.ilike(term),
            )
        )
    klienci = query.order_by(Klient.nazwisko.asc(), Klient.imie.asc()).all()
    return [_to_klient_response(k) for k in klienci]


def pobierz_klienta(db: Session, id_klient: int) -> KlientResponse:
    """Return a single active customer profile."""
    klient = (
        db.query(Klient)
        .filter(Klient.id_klient == id_klient, Klient.is_active.is_(True))
        .first()
    )
    if not klient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Klient nie istnieje."
        )
    return _to_klient_response(klient)


def historia_wypozyczen_klienta(
    db: Session, id_klient: int, tylko_aktywne: bool = False
) -> List[WypozyczenieListItem]:
    """Return rental history for a specific customer."""
    klient = (
        db.query(Klient)
        .filter(Klient.id_klient == id_klient, Klient.is_active.is_(True))
        .first()
    )
    if not klient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Klient nie istnieje."
        )

    query = db.query(Wypozyczenie).filter(
        Wypozyczenie.id_klient == id_klient,
        Wypozyczenie.is_active.is_(True),
    )
    if tylko_aktywne:
        query = query.filter(Wypozyczenie.data_zwrotu.is_(None))

    wypozyczenia = query.order_by(
        Wypozyczenie.data_wypozyczenia.desc(),
        Wypozyczenie.id_wypozyczenie.desc(),
    ).all()

    dzis = date.today()
    return [
        WypozyczenieListItem(
            id_wypozyczenie=w.id_wypozyczenie,
            id_klient=klient.id_klient,
            klient_nazwa=f"{klient.imie} {klient.nazwisko}",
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
        for w in wypozyczenia
    ]


def aktualizuj_klienta(
    db: Session, id_klient: int, payload: KlientUpdate
) -> KlientResponse:
    """Update customer profile, rental limit, or block status."""
    klient = (
        db.query(Klient)
        .filter(Klient.id_klient == id_klient, Klient.is_active.is_(True))
        .first()
    )
    if not klient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Klient nie istnieje."
        )

    updates = payload.model_dump(exclude_unset=True)
    if "email" in updates:
        conflict = (
            db.query(Klient)
            .filter(
                Klient.email == updates["email"],
                Klient.id_klient != id_klient,
            )
            .first()
        )
        if conflict:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Klient o podanym adresie e-mail już istnieje.",
            )

    for key, value in updates.items():
        setattr(klient, key, value)

    try:
        db.commit()
        db.refresh(klient)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Błąd integralności danych klienta.",
        )
    return _to_klient_response(klient)


def usun_klienta_soft(db: Session, id_klient: int) -> dict[str, str]:
    """Soft-delete a customer if they have no unreturned rentals or unpaid penalties."""
    klient = (
        db.query(Klient)
        .filter(Klient.id_klient == id_klient, Klient.is_active.is_(True))
        .first()
    )
    if not klient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Klient nie istnieje."
        )
    if any(w.data_zwrotu is None and w.is_active for w in klient.wypozyczenia):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Klient posiada niezwrócone nośniki.",
        )
    if any(
        w.is_active
        and w.oplata_karna is not None
        and w.oplata_karna.is_active
        and not w.oplata_karna.is_paid
        for w in klient.wypozyczenia
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Klient posiada nieopłacone opłaty karne.",
        )

    klient.is_active = False
    db.commit()
    return {"komunikat": f"Klient ID={id_klient} oznaczony jako nieaktywny."}
