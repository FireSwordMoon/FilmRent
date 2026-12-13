from datetime import date
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class WypozyczenieCreate(BaseModel):
    id_klient: int = Field(..., gt=0)
    kod_kreskowy: str = Field(..., min_length=4, max_length=50)
    liczba_dni: int = Field(default=3, ge=1, le=30)
    z_rezerwacji: bool = Field(
        default=False,
        description="Pozwala wydać egzemplarz o statusie ZAREZERWOWANY.",
    )

    @field_validator("kod_kreskowy", mode="before")
    @classmethod
    def normalize_barcode(cls, v: object) -> object:
        return v.strip().upper() if isinstance(v, str) else v


class WypozyczenieResponse(BaseModel):
    id_wypozyczenie: int
    id_klient: int
    id_egzemplarz: int
    kod_kreskowy: str
    tytul_filmu: str
    data_wypozyczenia: date
    planowana_data: date
    data_zwrotu: Optional[date]
    koszt_stawka: Decimal
    oplata_karna: Decimal
    komunikat: str


class WypozyczenieListItem(BaseModel):
    id_wypozyczenie: int
    id_klient: int
    klient_nazwa: str
    id_egzemplarz: int
    kod_kreskowy: str
    tytul_filmu: str
    data_wypozyczenia: date
    planowana_data: date
    data_zwrotu: Optional[date]
    koszt_stawka: Decimal
    oplata_karna: Decimal
    kara_oplacona: Optional[bool]
    czy_przetrzymane: bool


class ZwrotRequest(BaseModel):
    id_wypozyczenie: Optional[int] = Field(None, gt=0)
    kod_kreskowy: Optional[str] = Field(None, min_length=4, max_length=50)
    faktyczna_data_zwrotu: date = Field(default_factory=date.today)
    czy_uszkodzony: bool = Field(default=False)

    @field_validator("kod_kreskowy", mode="before")
    @classmethod
    def normalize_barcode(cls, v: object) -> object:
        return v.strip().upper() if isinstance(v, str) else v

    @model_validator(mode="after")
    def check_identifier(self) -> "ZwrotRequest":
        if not self.id_wypozyczenie and not self.kod_kreskowy:
            raise ValueError(
                "Należy podać 'id_wypozyczenie' lub 'kod_kreskowy' nośnika."
            )
        return self


class ZwrotResponse(BaseModel):
    id_wypozyczenie: int
    kod_kreskowy: str
    tytul_filmu: str
    planowana_data: date
    data_zwrotu: date
    dni_opoznienia: int
    koszt_podstawowy: Decimal
    id_kara: Optional[int] = None
    oplata_karna: Decimal
    kara_oplacona: Optional[bool] = None
    do_zaplaty_razem: Decimal
    nowy_status_nosnika: str


class OplataKarnaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_kara: int
    id_wypozyczenie: int
    id_klient: int
    klient_nazwa: str
    kod_kreskowy: str
    tytul_filmu: str
    kwota: Decimal
    is_paid: bool


class OplataKarnaZaplacResponse(BaseModel):
    id_kara: int
    id_wypozyczenie: int
    kwota: Decimal
    is_paid: bool
    komunikat: str


class RezerwacjaResponse(BaseModel):
    kod_kreskowy: str
    status: str
    komunikat: str
