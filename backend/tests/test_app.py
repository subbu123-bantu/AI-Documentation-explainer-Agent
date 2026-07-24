from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_home_route():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Documentation AI is running"}


def test_auth_flow():
    username = "testuser"
    password = "testpass123"
    email = "test@example.com"

    resp = client.post(
        "/auth/register",
        json={"username": username, "email": email, "password": password},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert "access_token" in data
    assert "refresh_token" in data

    resp = client.post(
        "/auth/login",
        json={"username": username, "password": password},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data

    token = data["access_token"]

    resp = client.get(
        "/documents",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert resp.json() == []

    resp = client.get("/documents")
    assert resp.status_code == 401


def test_auth_blocks_unauthenticated():
    endpoints = ["/crawl", "/ask", "/search", "/documents", "/documents/1"]
    for ep in endpoints:
        if ep in ("/crawl",):
            resp = client.post(ep, json={"url": "http://example.com"})
        elif ep in ("/ask", "/search"):
            resp = client.post(ep, json={"query": "test"})
        else:
            resp = client.get(ep)
        assert resp.status_code == 401, f"{ep} returned {resp.status_code}, expected 401"
