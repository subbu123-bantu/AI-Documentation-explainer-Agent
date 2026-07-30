from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from backend.main import app
from backend.api.dependencies.auth import get_current_user
from backend.models.user import User
from backend.api.dependencies.database import get_db


def _override_db():
    mock_db = MagicMock()
    yield mock_db


def _override_user():
    return User(id=1, username="testuser", email="test@example.com", is_active=True)


app.dependency_overrides[get_db] = _override_db
app.dependency_overrides[get_current_user] = _override_user

client = TestClient(app)


def test_home_route():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Documentation AI is running"}


def test_auth_blocks_unauthenticated():
    app.dependency_overrides.clear()
    endpoints = ["/crawl", "/ask", "/search", "/documents", "/documents/1"]
    for ep in endpoints:
        if ep in ("/crawl",):
            resp = client.post(ep, json={"url": "http://example.com"})
        elif ep in ("/ask", "/search"):
            resp = client.post(ep, json={"query": "test"})
        else:
            resp = client.get(ep)
        assert resp.status_code == 401, f"{ep} returned {resp.status_code}, expected 401"
