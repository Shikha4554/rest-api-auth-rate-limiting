"""
Rate-limit values come from app.config.Settings defaults (in-memory storage
backend during tests, see conftest.py): RATE_LIMIT_REGISTER=3/minute,
RATE_LIMIT_LOGIN=5/minute, RATE_LIMIT_AUTHENTICATED=1000/hour.
"""


def test_register_endpoint_enforces_per_ip_limit(client):
    for i in range(3):
        resp = client.post(
            "/auth/register", json={"email": f"user{i}@example.com", "password": "password123"}
        )
        assert resp.status_code == 201

    resp = client.post(
        "/auth/register", json={"email": "one-too-many@example.com", "password": "password123"}
    )
    assert resp.status_code == 429
    assert "Retry-After" in resp.headers or "retry-after" in {k.lower() for k in resp.headers}


def test_login_endpoint_enforces_per_ip_limit(client):
    client.post(
        "/auth/register", json={"email": "bob@example.com", "password": "correct-password"}
    )

    for _ in range(5):
        resp = client.post(
            "/auth/login", json={"email": "bob@example.com", "password": "wrong-password"}
        )
        assert resp.status_code == 401

    resp = client.post(
        "/auth/login", json={"email": "bob@example.com", "password": "wrong-password"}
    )
    assert resp.status_code == 429


def test_rate_limit_headers_present(client):
    resp = client.post(
        "/auth/register", json={"email": "carol@example.com", "password": "password123"}
    )
    assert resp.status_code == 201
    headers = {k.lower() for k in resp.headers}
    assert "x-ratelimit-limit" in headers
    assert "x-ratelimit-remaining" in headers


def test_each_route_has_its_own_rate_limit_bucket(client):
    """Each @limiter.limit()-decorated route gets its own bucket, keyed independently
    per route+key: exhausting /auth/register's limit must not affect /auth/login or
    other endpoints even though both key on the same client IP."""
    for i in range(3):
        resp = client.post(
            "/auth/register", json={"email": f"quota{i}@example.com", "password": "password123"}
        )
        assert resp.status_code == 201
    # The register bucket is now exhausted for this IP.
    assert (
        client.post(
            "/auth/register", json={"email": "overflow@example.com", "password": "password123"}
        ).status_code
        == 429
    )

    # /auth/login has its own independent bucket and still works normally.
    resp = client.post(
        "/auth/login", json={"email": "quota0@example.com", "password": "password123"}
    )
    assert resp.status_code == 200
