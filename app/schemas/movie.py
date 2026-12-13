from decimal import Decimal
from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


def _clean_non_empty_text(v: str, field_label: str) -> str:
    cleaned = " ".join(v.strip().split())
    if not cleaned:
        raise ValueError(f"Pole '{field_label}' nie może być puste.")
    return cleaned


def _clean_person_name(v: str) -> str:
    cleaned = " ".join(v.strip().split())
    if len(cleaned) < 2:
        raise ValueError("Imię i nazwisko muszą mieć co najmniej 2 znaki.")
    if not cleaned.replace("-", "").replace(" ", "").replace(".", "").isalpha():
        raise ValueError("Imię i nazwisko mogą zawierać wyłącznie litery.")
    return cleaned.title()


# --- Słowniki i Cenniki ---


class KategoriaCenowaCreate(BaseModel):
    nazwa: str = Field(..., min_length=2, max_length=50, examples=["Premium"])
    stawka_doba: Decimal = Field(..., gt=0, le=Decimal("9999.99"), examples=[15.00])

    @field_validator("nazwa")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return _clean_non_empty_text(v, "nazwa")


class KategoriaCenowaUpdate(BaseModel):
    nazwa: Optional[str] = Field(None, min_length=2, max_length=50)
    stawka_doba: Optional[Decimal] = Field(None, gt=0, le=Decimal("9999.99"))

    @field_validator("nazwa")
    @classmethod
    def clean_name(cls, v: Optional[str]) -> Optional[str]:
        return _clean_non_empty_text(v, "nazwa") if v is not None else None


class KategoriaCenowaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_kategoria: int
    nazwa: str
    stawka_doba: Decimal
    is_active: bool


class TypNosnikaCreate(BaseModel):
    nazwa: str = Field(..., min_length=2, max_length=50, examples=["VHS Collector"])
    mnoznik_ceny: Decimal = Field(
        default=Decimal("1.00"), gt=0, le=Decimal("99.99"), examples=[1.50]
    )

    @field_validator("nazwa")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return _clean_non_empty_text(v, "nazwa")


class TypNosnikaUpdate(BaseModel):
    nazwa: Optional[str] = Field(None, min_length=2, max_length=50)
    mnoznik_ceny: Optional[Decimal] = Field(None, gt=0, le=Decimal("99.99"))

    @field_validator("nazwa")
    @classmethod
    def clean_name(cls, v: Optional[str]) -> Optional[str]:
        return _clean_non_empty_text(v, "nazwa") if v is not None else None


class TypNosnikaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_typ_nosnika: int
    nazwa: str
    mnoznik_ceny: Decimal
    is_active: bool


class GatunekCreate(BaseModel):
    nazwa: str = Field(..., min_length=2, max_length=50, examples=["Thriller"])

    @field_validator("nazwa")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return _clean_non_empty_text(v, "nazwa")


class GatunekResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_gatunek: int
    nazwa: str
    is_active: bool


class OsobaCreate(BaseModel):
    imie: str = Field(..., min_length=2, max_length=60, examples=["Quentin"])
    nazwisko: str = Field(..., min_length=2, max_length=80, examples=["Tarantino"])

    @field_validator("imie", "nazwisko")
    @classmethod
    def clean_person(cls, v: str) -> str:
        return _clean_person_name(v)


class OsobaUpdate(BaseModel):
    imie: Optional[str] = Field(None, min_length=2, max_length=60)
    nazwisko: Optional[str] = Field(None, min_length=2, max_length=80)

    @field_validator("imie", "nazwisko")
    @classmethod
    def clean_person(cls, v: Optional[str]) -> Optional[str]:
        return _clean_person_name(v) if v is not None else None


class OsobaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_osoba: int
    imie: str
    nazwisko: str
    is_active: bool


# --- Filmy i Egzemplarze ---


class FilmCreate(BaseModel):
    tytul: str = Field(..., min_length=1, max_length=150, examples=["Diuna: Część Druga"])
    rok_premiery: int = Field(..., ge=1888, le=2100, examples=[2024])
    id_kategoria: int = Field(..., gt=0)
    gatunki_ids: List[int] = Field(default_factory=list)
    rezyserzy_ids: List[int] = Field(default_factory=list)
    aktorzy_ids: List[int] = Field(default_factory=list)

    @field_validator("tytul")
    @classmethod
    def clean_title(cls, v: str) -> str:
        return _clean_non_empty_text(v, "tytul")

    @field_validator("gatunki_ids", "rezyserzy_ids", "aktorzy_ids")
    @classmethod
    def deduplicate_positive_ids(cls, ids: List[int]) -> List[int]:
        if any(i <= 0 for i in ids):
            raise ValueError("Identyfikatory relacji muszą być liczbami dodatnimi.")
        return list(dict.fromkeys(ids))


class FilmUpdate(BaseModel):
    tytul: Optional[str] = Field(None, min_length=1, max_length=150)
    rok_premiery: Optional[int] = Field(None, ge=1888, le=2100)
    id_kategoria: Optional[int] = Field(None, gt=0)
    gatunki_ids: Optional[List[int]] = None
    rezyserzy_ids: Optional[List[int]] = None
    aktorzy_ids: Optional[List[int]] = None

    @field_validator("tytul")
    @classmethod
    def clean_title(cls, v: Optional[str]) -> Optional[str]:
        return _clean_non_empty_text(v, "tytul") if v is not None else None

    @field_validator("gatunki_ids", "rezyserzy_ids", "aktorzy_ids")
    @classmethod
    def deduplicate_positive_ids(cls, ids: Optional[List[int]]) -> Optional[List[int]]:
        if ids is None:
            return None
        if any(i <= 0 for i in ids):
            raise ValueError("Identyfikatory relacji muszą być liczbami dodatnimi.")
        return list(dict.fromkeys(ids))


class FilmCreatedResponse(BaseModel):
    id_film: int
    tytul: str
    komunikat: str


class EgzemplarzCreate(BaseModel):
    id_film: int = Field(..., gt=0)
    id_typ_nosnika: int = Field(..., gt=0)
    kod_kreskowy: str = Field(
        ...,
        min_length=4,
        max_length=50,
        pattern=r"^[A-Z0-9\-]+$",
        examples=["FR-4K-00112"],
    )

    @field_validator("kod_kreskowy", mode="before")
    @classmethod
    def normalize_barcode(cls, v: object) -> object:
        return v.strip().upper() if isinstance(v, str) else v


class EgzemplarzCreatedResponse(BaseModel):
    id_egzemplarz: int
    kod_kreskowy: str
    status: str


class EgzemplarzStatusUpdate(BaseModel):
    status: Literal["DOSTEPNY", "WYPOZYCZONY", "ZAREZERWOWANY", "USZKODZONY"]


class EgzemplarzStatusResponse(BaseModel):
    kod_kreskowy: str
    nowy_status: str


class EgzemplarzResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_egzemplarz: int
    id_film: int
    kod_kreskowy: str
    status: str
    tytul_filmu: str
    typ_nosnika: str
    stawka_dobowa_brutto: Decimal


class FilmListItemResponse(BaseModel):
    id_film: int
    tytul: str
    rok_premiery: int
    kategoria: str
    stawka_bazowa: Decimal
    gatunki: List[str]
    rezyserzy: List[str]
    aktorzy: List[str]
    liczba_egzemplarzy: int
    dostepne_egzemplarze: int


class FilmDetailResponse(FilmListItemResponse):
    egzemplarze: List[EgzemplarzResponse]


class ExternalImportRequest(BaseModel):
    zapytanie: str = Field(..., min_length=2, max_length=100, examples=["Inception"])
    limit: int = Field(default=3, ge=1, le=10)
    id_kategoria: int = Field(..., gt=0)

    @field_validator("zapytanie")
    @classmethod
    def clean_query(cls, v: str) -> str:
        return _clean_non_empty_text(v, "zapytanie")


class ExternalImportResponse(BaseModel):
    zrodlo: str
    zaimportowane_filmy: List[FilmCreatedResponse]
    pominiete_duplikaty: List[str]
