from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.config import get_settings

settings = get_settings()


def rate_limit_key(request: Request) -> str:
    """Rate-limit by authenticated user id when available, otherwise by client IP.

    ``app.dependencies.get_current_user`` stashes the resolved user on
    ``request.state.user`` before this key function runs (FastAPI resolves
    endpoint dependencies before slowapi's per-route decorator executes),
    so authenticated requests get their own bucket instead of sharing the
    caller's IP bucket with every other client behind the same NAT/proxy.
    """
    user = getattr(request.state, "user", None)
    if user is not None:
        return f"user:{user.id}"
    return f"ip:{get_remote_address(request)}"


limiter = Limiter(
    key_func=rate_limit_key,
    storage_uri=settings.redis_url,
    headers_enabled=True,
    default_limits=[settings.rate_limit_default],
    swallow_errors=False,
)
