import pytest

from api.app import create_app


@pytest.fixture
def client(index):
    return create_app(index).test_client()


def test_health(client, index):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json["jobs"] == len(index.jobs)


def test_categories(client):
    response = client.get("/categories")
    assert response.status_code == 200
    assert "Web Development" in response.json["categories"]


def test_recommend(client):
    response = client.post("/recommend", json={"skills": "shopify store"})
    assert response.status_code == 200
    assert response.json["results"][0]["title"] == "Shopify store setup"


@pytest.mark.parametrize("body", ["hello", "[1, 2]", "{}"])
def test_bad_body_gives_400(client, body):
    response = client.post("/recommend", data=body, content_type="application/json")
    assert response.status_code == 400
    assert "errors" in response.json


def test_http_errors_are_json(client):
    assert client.get("/nothing").status_code == 404
    assert client.get("/recommend").status_code == 405
    assert client.post("/recommend", json={"skills": "x" * 20_000}).status_code == 413
