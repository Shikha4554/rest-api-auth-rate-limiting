from contextlib import asynccontextmanager

from fastapi import FastAPI
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.database import init_db
from app.rate_limit import limiter
from app.routers import auth, items, users


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="REST API with Authentication and Rate Limiting",
    description=(
        "Example REST API demonstrating JWT + API-key authentication and "
        "Redis-backed, per-user/per-IP rate limiting."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(items.router)


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok"}
