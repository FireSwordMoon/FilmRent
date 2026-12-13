from fastapi import APIRouter

from app.api.v1.endpoints import (
    auth,
    katalog,
    klienci,
    raporty,
    transakcje,
    users,
)
from app.core.config import settings

api_router = APIRouter(prefix=settings.API_V1_PREFIX)

api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(klienci.router)
api_router.include_router(katalog.router)
api_router.include_router(transakcje.router)
api_router.include_router(raporty.router)
