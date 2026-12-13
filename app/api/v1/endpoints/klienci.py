from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_roles
from app.schemas.client import KlientCreate, KlientResponse, KlientUpdate
from app.schemas.rental import WypozyczenieListItem
from app.services import client_service

router = APIRouter(
    prefix="/klienci",
    tags=["Zarządzanie Klientami (WB.01)"],
    dependencies=[Depends(require_roles("PRACOWNIK", "MENEDZER", "ADMIN"))],
)


@router.post(
    "/",
    response_model=KlientResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Rejestracja nowego klienta",
)
def utworz_klienta(
    payload: KlientCreate, db: Session = Depends(get_db)
) -> KlientResponse:
    return client_service.utworz_klienta(db, payload)


@router.get(
    "/",
    response_model=List[KlientResponse],
    summary="Lista aktywnych klientów z wyszukiwaniem",
)
def lista_klientow(
    szukaj: Optional[str] = Query(
        None, description="Filtruj po imieniu, nazwisku lub adresie e-mail."
    ),
    db: Session = Depends(get_db),
) -> List[KlientResponse]:
    return client_service.lista_klientow(db, szukaj=szukaj)


@router.get(
    "/{id_klient}",
    response_model=KlientResponse,
    summary="Szczegóły profilu klienta",
)
def pobierz_klienta(
    id_klient: int, db: Session = Depends(get_db)
) -> KlientResponse:
    return client_service.pobierz_klienta(db, id_klient)


@router.get(
    "/{id_klient}/wypozyczenia",
    response_model=List[WypozyczenieListItem],
    summary="Historia wypożyczeń klienta",
)
def historia_wypozyczen_klienta(
    id_klient: int,
    tylko_aktywne: bool = Query(False),
    db: Session = Depends(get_db),
) -> List[WypozyczenieListItem]:
    return client_service.historia_wypozyczen_klienta(
        db, id_klient, tylko_aktywne=tylko_aktywne
    )


@router.patch(
    "/{id_klient}",
    response_model=KlientResponse,
    summary="Aktualizacja danych, limitu lub blokady klienta",
)
def aktualizuj_klienta(
    id_klient: int, payload: KlientUpdate, db: Session = Depends(get_db)
) -> KlientResponse:
    return client_service.aktualizuj_klienta(db, id_klient, payload)


@router.delete(
    "/{id_klient}",
    summary="Soft-delete klienta (z weryfikacją zwrotów i zaległych kar)",
)
def usun_klienta_soft(
    id_klient: int, db: Session = Depends(get_db)
) -> dict[str, str]:
    return client_service.usun_klienta_soft(db, id_klient)
