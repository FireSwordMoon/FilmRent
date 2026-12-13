from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.models.user import User
from app.schemas.user import UserResponse

router = APIRouter(prefix="/users", tags=["Użytkownicy"])


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Profil aktualnie zalogowanego operatora",
)
def read_current_user(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)
