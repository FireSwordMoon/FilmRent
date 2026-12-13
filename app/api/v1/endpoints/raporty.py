from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_roles
from app.schemas.report import RaportResponse, RaportZaleglosciResponse
from app.services import report_service

router = APIRouter(
    prefix="/raporty",
    tags=["Transakcja T3: Raporty Analityczne"],
    dependencies=[Depends(require_roles("MENEDZER", "ADMIN"))],
)


@router.get(
    "/popularnosc",
    response_model=RaportResponse,
    summary="Dashboard Menedżera: Ranking popularności i przychodów (T3)",
)
def pobierz_raport_popularnosci(
    data_od: Optional[date] = Query(None),
    data_do: Optional[date] = Query(None),
    gatunek: Optional[str] = Query(None),
    typ_nosnika: Optional[str] = Query(None),
    rezyser: Optional[str] = Query(None),
    min_wypozyczen: int = Query(1, ge=1, le=10000),
    db: Session = Depends(get_db),
) -> RaportResponse:
    return report_service.generuj_raport_popularnosci(
        db,
        data_od=data_od,
        data_do=data_do,
        gatunek=gatunek,
        typ_nosnika=typ_nosnika,
        rezyser=rezyser,
        min_wypozyczen=min_wypozyczen,
    )


@router.get(
    "/zaleglosci",
    response_model=RaportZaleglosciResponse,
    summary="Monitoring przetrzymanych zwrotów i nieopłaconych kar",
)
def pobierz_raport_zaleglosci(
    db: Session = Depends(get_db),
) -> RaportZaleglosciResponse:
    return report_service.generuj_raport_zaleglosci(db)
