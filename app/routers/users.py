from fastapi import APIRouter, Depends, Request, Response

from app.config import get_settings
from app.dependencies import get_current_user
from app.models import User
from app.rate_limit import limiter
from app.schemas import UserOut

settings = get_settings()
router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserOut)
@limiter.limit(settings.rate_limit_authenticated)
def read_current_user(
    request: Request, response: Response, current_user: User = Depends(get_current_user)
):
    """Accepts either a JWT bearer token or an X-API-Key header."""
    return current_user
