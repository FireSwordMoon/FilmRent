from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_roles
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
from app.services import rental_service

router = APIRouter(
    prefix="/transakcje",
    tags=["Transakcje Biznesowe (T1, T2, Rezerwacje, Kary)"],
    dependencies=[Depends(require_roles("PRACOWNIK", "MENEDZER", "ADMIN"))],
)


@router.get(
    "/wypozyczenia",
    response_model=List[WypozyczenieListItem],
    summary="Lista wypożyczeń (aktywne, przetrzymane, archiwalne)",
)
def lista_wypozyczen(
    tylko_aktywne: bool = Query(False),
    tylko_przetrzymane: bool = Query(False),
    id_klient: Optional[int] = Query(None, gt=0),
    db: Session = Depends(get_db),
) -> List[WypozyczenieListItem]:
    return rental_service.lista_wypozyczen(
        db,
        tylko_aktywne=tylko_aktywne,
        tylko_przetrzymane=tylko_przetrzymane,
        id_klient=id_klient,
    )


@router.post(
    "/wypozyczenie",
    response_model=WypozyczenieResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Transakcja T1: Rejestracja wypożyczenia",
)
def rejestruj_wypozyczenie(
    payload: WypozyczenieCreate, db: Session = Depends(get_db)
) -> WypozyczenieResponse:
    return rental_service.wykonaj_wypozyczenie(db, payload)


@router.post(
    "/zwrot",
    response_model=ZwrotResponse,
    summary="Transakcja T2: Zwrot nośnika i naliczenie kary 1:1",
)
def rejestruj_zwrot(
    payload: ZwrotRequest, db: Session = Depends(get_db)
) -> ZwrotResponse:
    return rental_service.wykonaj_zwrot(db, payload)


@router.post(
    "/rezerwacja/{kod_kreskowy}",
    response_model=RezerwacjaResponse,
    summary="Rezerwacja dostępnego egzemplarza",
)
def rezerwuj_egzemplarz(
    kod_kreskowy: str, db: Session = Depends(get_db)
) -> RezerwacjaResponse:
    return rental_service.rezerwuj_egzemplarz(db, kod_kreskowy)


@router.delete(
    "/rezerwacja/{kod_kreskowy}",
    response_model=RezerwacjaResponse,
    summary="Anulowanie rezerwacji egzemplarza",
)
def anuluj_rezerwacje(
    kod_kreskowy: str, db: Session = Depends(get_db)
) -> RezerwacjaResponse:
    return rental_service.anuluj_rezerwacje(db, kod_kreskowy)


@router.get(
    "/kary",
    response_model=List[OplataKarnaResponse],
    summary="Lista opłat karnych (relacja 1:1 z wypożyczeniem)",
)
def lista_kar(
    tylko_nieoplacone: bool = Query(False),
    id_klient: Optional[int] = Query(None, gt=0),
    db: Session = Depends(get_db),
) -> List[OplataKarnaResponse]:
    return rental_service.lista_kar(
        db, tylko_nieoplacone=tylko_nieoplacone, id_klient=id_klient
    )


@router.post(
    "/kary/{id_kara}/oplac",
    response_model=OplataKarnaZaplacResponse,
    summary="Rozliczenie (opłacenie) zaległej opłaty karnej",
)
def oplac_kare(
    id_kara: int, db: Session = Depends(get_db)
) -> OplataKarnaZaplacResponse:
    return rental_service.oplac_kare(db, id_kara)
