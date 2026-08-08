import pytest


@pytest.fixture()
def auth_headers(client):
    client.post("/auth/register", json={"email": "owner@example.com", "password": "password123"})
    tokens = client.post(
        "/auth/login", json={"email": "owner@example.com", "password": "password123"}
    ).json()
    return {"Authorization": f"Bearer {tokens['access_token']}"}


def test_create_and_list_items(client, auth_headers):
    resp = client.post(
        "/items", json={"name": "Widget", "description": "A test widget"}, headers=auth_headers
    )
    assert resp.status_code == 201
    item = resp.json()
    assert item["name"] == "Widget"

    list_resp = client.get("/items", headers=auth_headers)
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1


def test_items_require_auth(client):
    assert client.get("/items").status_code == 401
    assert client.post("/items", json={"name": "x"}).status_code == 401


def test_get_and_delete_item(client, auth_headers):
    created = client.post("/items", json={"name": "Gadget"}, headers=auth_headers).json()

    get_resp = client.get(f"/items/{created['id']}", headers=auth_headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["name"] == "Gadget"

    delete_resp = client.delete(f"/items/{created['id']}", headers=auth_headers)
    assert delete_resp.status_code == 204

    assert client.get(f"/items/{created['id']}", headers=auth_headers).status_code == 404


def test_users_cannot_access_each_others_items(client, auth_headers):
    created = client.post("/items", json={"name": "Private"}, headers=auth_headers).json()

    client.post("/auth/register", json={"email": "other@example.com", "password": "password123"})
    other_tokens = client.post(
        "/auth/login", json={"email": "other@example.com", "password": "password123"}
    ).json()
    other_headers = {"Authorization": f"Bearer {other_tokens['access_token']}"}

    resp = client.get(f"/items/{created['id']}", headers=other_headers)
    assert resp.status_code == 404
    assert client.get("/items", headers=other_headers).json() == []
