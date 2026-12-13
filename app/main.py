from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings

OPENAPI_TAGS = [
    {
        "name": "Healthcheck",
        "description": "Weryfikacja dostępności serwera API.",
    },
    {
        "name": "Autoryzacja",
        "description": "Rejestracja i logowanie operatorów/menedżerów (JWT).",
    },
    {
        "name": "Użytkownicy",
        "description": "Podgląd profilu aktualnie zalogowanego operatora.",
    },
    {
        "name": "Zarządzanie Klientami (WB.01)",
        "description": "Rejestracja, wyszukiwanie, limity, blokady i historia wypożyczeń klientów.",
    },
    {
        "name": "Katalog Filmów, Słowników i Egzemplarzy (WB.01)",
        "description": "Zarządzanie kategoriami cenowymi, nośnikami, gatunkami, osobami, filmami, egzemplarzami oraz importem zewnętrznym.",
    },
    {
        "name": "Transakcje Biznesowe (T1, T2, Rezerwacje, Kary)",
        "description": "Transakcje T1 (wypożyczenie), T2 (zwrot + naliczenie kary 1:1), rezerwacje oraz rozliczanie kar.",
    },
    {
        "name": "Transakcja T3: Raporty Analityczne",
        "description": "Ranking popularności i przychodów oraz monitoring zaległości dla Menedżera.",
    },
]

app = FastAPI(
    title=settings.PROJECT_NAME,
    description=(
        "Backend REST API dla systemu FilmRent"
    ),
    version=settings.VERSION,
    openapi_tags=OPENAPI_TAGS,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/", tags=["Healthcheck"])
def root() -> dict[str, str]:
    """Root healthcheck endpoint."""
    return {
        "system": "FilmRent Backend API",
        "status": "ONLINE",
        "swagger": "/docs",
        "redoc": "/redoc",
    }


@app.get("/health", tags=["Healthcheck"])
def health() -> dict[str, str]:
    """Liveness probe endpoint."""
    return {"status": "ok"}
