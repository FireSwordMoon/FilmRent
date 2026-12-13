from datetime import date
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel


class RaportPozycja(BaseModel):
    id_film: int
    tytul: str
    rezyser: str
    liczba_wypozyczen: int
    przychod_podstawowy: Decimal
    przychod_kary: Decimal
    laczny_przychod: Decimal


class RaportResponse(BaseModel):
    data_od: Optional[date]
    data_do: Optional[date]
    filtr_gatunek: Optional[str]
    filtr_nosnik: Optional[str]
    filtr_rezyser: Optional[str]
    min_wypozyczen: int = 1
    suma_wypozyczen: int
    suma_przychodow: Decimal
    ranking: List[RaportPozycja]


class ZaleglePozycja(BaseModel):
    id_wypozyczenie: int
    id_klient: int
    klient_nazwa: str
    email: str
    kod_kreskowy: str
    tytul_filmu: str
    data_wypozyczenia: date
    planowana_data: date
    data_zwrotu: Optional[date]
    dni_po_terminie: int
    id_kara: Optional[int]
    kwota_kary: Decimal
    kara_oplacona: bool


class RaportZaleglosciResponse(BaseModel):
    liczba_przetrzymanych_aktywnych: int
    liczba_nieoplaconych_kar: int
    laczna_kwota_nieoplaconych_kar: Decimal
    pozycje: List[ZaleglePozycja]
