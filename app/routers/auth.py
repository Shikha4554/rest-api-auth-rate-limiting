from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.dependencies import get_current_user_jwt_only
from app.models import APIKey, User
from app.rate_limit import limiter
from app.schemas import (
    AccessToken,
    APIKeyCreate,
    APIKeyCreated,
    APIKeyOut,
    LoginRequest,
    RefreshRequest,
    TokenPair,
    UserCreate,
    UserOut,
)
from app.security import (
    InvalidTokenError,
    TokenType,
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_api_key,
    hash_password,
    verify_password,
)

settings = get_settings()
router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
@limiter.limit(settings.rate_limit_register)
def register(
    request: Request, response: Response, payload: UserCreate, db: Session = Depends(get_db)
):
    if db.query(User).filter(User.email == payload.email).first() is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    user = User(email=payload.email, hashed_password=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenPair)
@limiter.limit(settings.rate_limit_login)
def login(
    request: Request, response: Response, payload: LoginRequest, db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.email == payload.email).first()
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password"
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Inactive user")

    return TokenPair(
        access_token=create_access_token(user.id),
        refresh_token=create_refresh_token(user.id),
    )


@router.post("/refresh", response_model=AccessToken)
@limiter.limit(settings.rate_limit_login)
def refresh(
    request: Request, response: Response, payload: RefreshRequest, db: Session = Depends(get_db)
):
    try:
        user_id = decode_token(payload.refresh_token, TokenType.REFRESH)
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token"
        ) from exc

    user = db.query(User).filter(User.id == user_id).first()
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    return AccessToken(access_token=create_access_token(user.id))


@router.post("/api-keys", response_model=APIKeyCreated, status_code=status.HTTP_201_CREATED)
@limiter.limit(settings.rate_limit_authenticated)
def create_api_key(
    request: Request,
    response: Response,
    payload: APIKeyCreate,
    current_user: User = Depends(get_current_user_jwt_only),
    db: Session = Depends(get_db),
):
    full_key, prefix, hashed_key = generate_api_key()
    record = APIKey(user_id=current_user.id, name=payload.name, prefix=prefix, hashed_key=hashed_key)
    db.add(record)
    db.commit()
    db.refresh(record)

    return APIKeyCreated(
        id=record.id, name=record.name, api_key=full_key, created_at=record.created_at
    )


@router.get("/api-keys", response_model=list[APIKeyOut])
@limiter.limit(settings.rate_limit_authenticated)
def list_api_keys(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user_jwt_only),
    db: Session = Depends(get_db),
):
    return db.query(APIKey).filter(APIKey.user_id == current_user.id).all()


@router.delete("/api-keys/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(settings.rate_limit_authenticated)
def revoke_api_key(
    request: Request,
    response: Response,
    key_id: str,
    current_user: User = Depends(get_current_user_jwt_only),
    db: Session = Depends(get_db),
):
    record = (
        db.query(APIKey).filter(APIKey.id == key_id, APIKey.user_id == current_user.id).first()
    )
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API key not found")

    db.delete(record)
    db.commit()
