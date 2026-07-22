from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_home_route():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {"message": "Documentation AI is running"}


def test_crawl_endpoint():
    response = client.post(
        "/crawl",
        json={
            "url": "data:text/html,"
            "%3Chtml%3E%3Ctitle%3ET%3C/title%3E"
            "%3Ca%20href%3D%22/x%22%3Ex%3C/a%3E%3Cp%3EHello%3C/p%3E%3C/html%3E",
            "use_playwright": False,
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data) > 0
    assert data[0]["title"] == "T"
