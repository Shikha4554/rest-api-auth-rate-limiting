def register(client, email="alice@example.com", password="correct-horse-battery"):
    return client.post("/auth/register", json={"email": email, "password": password})


def login(client, email="alice@example.com", password="correct-horse-battery"):
    return client.post("/auth/login", json={"email": email, "password": password})


def test_register_creates_user(client):
    resp = register(client)
    assert resp.status_code == 201
    body = resp.json()
    assert body["email"] == "alice@example.com"
    assert "password" not in body
    assert "hashed_password" not in body


def test_register_duplicate_email_rejected(client):
    register(client)
    resp = register(client)
    assert resp.status_code == 409


def test_login_wrong_password_rejected(client):
    register(client)
    resp = login(client, password="wrong-password")
    assert resp.status_code == 401


def test_login_returns_token_pair(client):
    register(client)
    resp = login(client)
    assert resp.status_code == 200
    body = resp.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["refresh_token"]


def test_refresh_issues_new_access_token(client):
    register(client)
    tokens = login(client).json()

    resp = client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert resp.status_code == 200
    assert resp.json()["access_token"]


def test_refresh_rejects_access_token(client):
    register(client)
    tokens = login(client).json()

    resp = client.post("/auth/refresh", json={"refresh_token": tokens["access_token"]})
    assert resp.status_code == 401


def test_users_me_requires_auth(client):
    resp = client.get("/users/me")
    assert resp.status_code == 401


def test_users_me_with_jwt(client):
    register(client)
    tokens = login(client).json()

    resp = client.get(
        "/users/me", headers={"Authorization": f"Bearer {tokens['access_token']}"}
    )
    assert resp.status_code == 200
    assert resp.json()["email"] == "alice@example.com"


def test_api_key_lifecycle(client):
    register(client)
    tokens = login(client).json()
    auth_headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    create_resp = client.post("/auth/api-keys", json={"name": "ci-key"}, headers=auth_headers)
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["api_key"]

    # The API key alone authenticates against /users/me.
    me_resp = client.get("/users/me", headers={"X-API-Key": created["api_key"]})
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "alice@example.com"

    list_resp = client.get("/auth/api-keys", headers=auth_headers)
    assert list_resp.status_code == 200
    keys = list_resp.json()
    assert len(keys) == 1
    assert "api_key" not in keys[0]  # plaintext is never returned again
    assert keys[0]["name"] == "ci-key"

    revoke_resp = client.delete(f"/auth/api-keys/{created['id']}", headers=auth_headers)
    assert revoke_resp.status_code == 204

    me_resp_after_revoke = client.get("/users/me", headers={"X-API-Key": created["api_key"]})
    assert me_resp_after_revoke.status_code == 401


def test_api_key_cannot_create_another_api_key(client):
    """/auth/api-keys is JWT-only (stricter) even though other endpoints accept either."""
    register(client)
    tokens = login(client).json()
    auth_headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    created = client.post(
        "/auth/api-keys", json={"name": "first"}, headers=auth_headers
    ).json()

    resp = client.post(
        "/auth/api-keys", json={"name": "second"}, headers={"X-API-Key": created["api_key"]}
    )
    assert resp.status_code == 401
