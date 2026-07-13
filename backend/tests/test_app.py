from fastapi.testclient import TestClient

from backend.crawler.runner import crawl
from backend.main import app


def test_home_route():
    response = TestClient(app).get("/")

    assert response.status_code == 200
    assert response.json() == {"message": "Documentation AI is running"}


def test_crawl_data_url():
    results = crawl(
        "data:text/html,%3Chtml%3E%3Ctitle%3ET%3C/title%3E"
        "%3Ca%20href%3D%22/x%22%3Ex%3C/a%3E%3Cp%3EHello%3C/p%3E%3C/html%3E"
    )

    assert results == [
        {
            "title": "T",
            "text": '<html><title>T</title><a href="/x">x</a><p>Hello</p></html>',
            "links": ["/x"],
        }
    ]
