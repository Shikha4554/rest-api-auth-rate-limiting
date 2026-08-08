from datetime import datetime, timezone

from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import APIKey, User
from app.security import InvalidTokenError, TokenType, decode_token, hash_api_key

# auto_error=False so we can fall back to API-key auth when no bearer token is present.
bearer_scheme = HTTPBearer(auto_error=False)


def _get_user_from_bearer(
    credentials: HTTPAuthorizationCredentials | None, db: Session
) -> User | None:
    if credentials is None:
        return None
    try:
        user_id = decode_token(credentials.credentials, TokenType.ACCESS)
    except InvalidTokenError:
        return None
    return db.query(User).filter(User.id == user_id).first()


def _get_user_from_api_key(api_key: str | None, db: Session) -> User | None:
    if not api_key:
        return None
    record = (
        db.query(APIKey)
        .filter(APIKey.hashed_key == hash_api_key(api_key), APIKey.is_active.is_(True))
        .first()
    )
    if record is None:
        return None
    record.last_used_at = datetime.now(timezone.utc)
    db.add(record)
    db.commit()
    return db.query(User).filter(User.id == record.user_id).first()


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    x_api_key: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    """Authenticate via JWT bearer token or X-API-Key header (either is accepted)."""
    user = _get_user_from_bearer(credentials, db) or _get_user_from_api_key(x_api_key, db)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Inactive user")

    # Let the rate limiter key on the authenticated user instead of raw IP.
    request.state.user = user
    return user


def get_current_user_jwt_only(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Stricter auth for sensitive endpoints (e.g. managing API keys): JWT only."""
    user = _get_user_from_bearer(credentials, db)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Inactive user")

    request.state.user = user
    return user
