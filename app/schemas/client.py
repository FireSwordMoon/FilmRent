from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


def _validate_human_name(v: str) -> str:
    cleaned = " ".join(v.strip().split())
    if len(cleaned) < 2:
        raise ValueError("Imię i nazwisko muszą mieć co najmniej 2 znaki.")
    if not cleaned.replace("-", "").replace(" ", "").isalpha():
        raise ValueError("Imię i nazwisko mogą zawierać wyłącznie litery.")
    return cleaned.title()


class KlientCreate(BaseModel):
    imie: str = Field(..., min_length=2, max_length=60, examples=["Jan"])
    nazwisko: str = Field(..., min_length=2, max_length=80, examples=["Kowalski"])
    email: EmailStr = Field(..., examples=["jan.kowalski@example.com"])
    telefon: str = Field(
        ..., pattern=r"^\+?[0-9\s\-]{9,15}$", examples=["+48 500 600 700"]
    )
    limit_wypozyczen: int = Field(default=5, ge=1, le=20)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, v: object) -> object:
        return v.strip().lower() if isinstance(v, str) else v

    @field_validator("imie", "nazwisko")
    @classmethod
    def capitalize_names(cls, v: str) -> str:
        return _validate_human_name(v)


class KlientUpdate(BaseModel):
    imie: Optional[str] = Field(None, min_length=2, max_length=60)
    nazwisko: Optional[str] = Field(None, min_length=2, max_length=80)
    email: Optional[EmailStr] = None
    telefon: Optional[str] = Field(None, pattern=r"^\+?[0-9\s\-]{9,15}$")
    limit_wypozyczen: Optional[int] = Field(None, ge=1, le=20)
    czy_zablokowany: Optional[bool] = None

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, v: object) -> object:
        return v.strip().lower() if isinstance(v, str) else v

    @field_validator("imie", "nazwisko")
    @classmethod
    def capitalize_names(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return _validate_human_name(v)


class KlientResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_klient: int
    imie: str
    nazwisko: str
    email: str
    telefon: str
    limit_wypozyczen: int
    czy_zablokowany: bool
    aktywne_wypozyczenia: int = 0
    nieoplacone_kary_liczba: int = 0
    nieoplacone_kary_kwota: Decimal = Decimal("0.00")
    is_active: bool
