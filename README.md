# REST API with Authentication and Rate Limiting

A FastAPI module demonstrating:

- **Authentication** — email/password registration and login issuing JWT
  access + refresh tokens, plus long-lived API keys for service-to-service
  access. Protected endpoints accept *either* a JWT bearer token or an
  `X-API-Key` header.
- **Rate limiting** — Redis-backed, per-route limits keyed by authenticated
  user id when available, falling back to client IP for anonymous requests
  (e.g. login/register, to blunt brute-force/credential-stuffing attempts).
- An example protected, rate-limited CRUD resource (`/items`) to show the
  pieces working together end to end.

## Stack

FastAPI, SQLAlchemy (SQLite by default, swap `DATABASE_URL` for Postgres/etc.),
`python-jose` for JWTs, `passlib`/`bcrypt` for password hashing, `slowapi`
(built on the `limits` library) with a Redis storage backend for rate
limiting.

## Project layout

```
app/
  main.py            FastAPI app, middleware, exception handlers
  config.py           Settings (env-driven)
  database.py          SQLAlchemy engine/session
  models.py             User, APIKey, Item
  schemas.py             Pydantic request/response models
  security.py             password hashing, JWT issuing/verification, API key generation
  dependencies.py           auth dependencies (JWT-only, and JWT-or-API-key)
  rate_limit.py               slowapi Limiter + the per-user/per-IP key function
  routers/
    auth.py                    register, login, refresh, API key management
    users.py                     /users/me
    items.py                      example protected CRUD resource
tests/                              pytest suite (in-memory rate-limit storage, no Redis needed)
```

## Running it

### With Docker Compose (Redis included)

```bash
cp .env.example .env   # set a real SECRET_KEY
docker compose up --build
```

The API is then at `http://localhost:8000` (interactive docs at `/docs`).

### Locally

Requires a Redis instance reachable at `REDIS_URL` (defaults to
`redis://localhost:6379/0`).

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # set a real SECRET_KEY

uvicorn app.main:app --reload
```

## Auth flow

1. `POST /auth/register` — `{ "email", "password" }` → creates a user.
2. `POST /auth/login` — `{ "email", "password" }` → `{ access_token, refresh_token }`.
3. Use `Authorization: Bearer <access_token>` on protected endpoints.
4. `POST /auth/refresh` — `{ "refresh_token" }` → a new `access_token` once the
   old one expires.
5. `POST /auth/api-keys` (JWT-only) — `{ "name" }` → `{ api_key, ... }`. The
   plaintext key is shown **once**; only its salted hash is stored. Use it as
   `X-API-Key: <api_key>` instead of a bearer token on endpoints that accept
   either.
6. `GET /auth/api-keys` / `DELETE /auth/api-keys/{id}` (JWT-only) — list/revoke
   keys.

`GET /users/me` and the `/items` endpoints accept either auth method via the
`get_current_user` dependency; API-key management itself requires a JWT
(`get_current_user_jwt_only`) so a leaked API key can't be used to mint more
keys.

## Rate limiting

Limits are configured via environment variables (see `.env.example`):

| Route(s)                          | Default limit  | Keyed by |
|------------------------------------|-----------------|----------|
| `POST /auth/register`               | `3/minute`       | client IP |
| `POST /auth/login`, `/auth/refresh`  | `5/minute`        | client IP |
| everything else (explicitly decorated)| `1000/hour`        | authenticated user id |
| any undecorated route (fallback)       | `100/minute`         | user id or IP |

Each `@limiter.limit(...)`-decorated route gets its **own** bucket — exhausting
`/auth/register`'s limit does not affect `/auth/login`. Authenticated
endpoints key on the user id (set on `request.state.user` by the auth
dependency) rather than IP, so requests from users behind the same NAT/proxy
don't share a quota, and a single user can't be starved by other traffic from
their network.

Exceeding a limit returns `429 Too Many Requests` with `Retry-After` and
`X-RateLimit-*` headers.

## Tests

```bash
pip install -r requirements.txt
pytest
```

Tests use `REDIS_URL=memory://` (an in-process `limits` storage backend) so
the suite runs without a real Redis server, while still exercising the exact
same rate-limiting code path used in production.
