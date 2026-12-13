from typing import Callable, Optional
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.user import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_PREFIX}/auth/login")
optional_oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_PREFIX}/auth/login",
    auto_error=False,
)


def _resolve_user_from_token(db: Session, token: str) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Nieprawidłowe dane uwierzytelniające.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_access_token(token)
        subject = payload.get("sub")
        if subject is None:
            raise credentials_exception
        user_id = int(subject)
    except (jwt.PyJWTError, ValueError):
        raise credentials_exception

    user = db.query(User).filter(User.id == user_id).first()
    if user is None or not user.is_active:
        raise credentials_exception
    return user


def get_current_user(
    db: Session = Depends(get_db),
    token: str = Depends(oauth2_scheme),
) -> User:
    """Resolve and validate the currently authenticated user from a Bearer JWT."""
    return _resolve_user_from_token(db, token)


def get_current_active_admin(
    current_user: User = Depends(get_current_user),
) -> User:
    """Ensure the authenticated user has administrator privileges."""
    if not current_user.is_admin and current_user.role != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Brak uprawnień administratora.",
        )
    return current_user


def require_roles(*allowed_roles: str) -> Callable[..., Optional[User]]:
    """Role-based access dependency enforced when settings.REQUIRE_AUTH is enabled."""

    def _dependency(
        db: Session = Depends(get_db),
        token: Optional[str] = Depends(optional_oauth2_scheme),
    ) -> Optional[User]:
        if not settings.REQUIRE_AUTH and token is None:
            return None
        if not token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Wymagane uwierzytelnienie Bearer JWT.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        user = _resolve_user_from_token(db, token)
        if allowed_roles and user.role not in allowed_roles and not user.is_admin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Brak wymaganych uprawnień ({', '.join(allowed_roles)})."
                ),
            )
        return user

    return _dependency
