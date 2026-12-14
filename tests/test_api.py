"""API tests: what the users and the hosting platform rely on."""

import pytest

HOUSE = {"area_sqft": 1800, "bedrooms": 3, "bathrooms": 2, "age_years": 20, "distance_km": 8}


def test_page_and_health(client):
    assert "house" in client.get("/").text.lower()
    assert client.get("/health").json()["status"] == "ok"


def test_prediction_is_sensible(client):
    small = client.post("/predict", json=HOUSE).json()["price"]
    large = client.post("/predict", json={**HOUSE, "area_sqft": 2800}).json()["price"]
    assert 300_000 < small < 600_000
    assert large > small


def test_prediction_never_negative(client):
    worst = {"area_sqft": 400, "bedrooms": 1, "bathrooms": 1, "age_years": 80, "distance_km": 40}
    assert client.post("/predict", json=worst).json()["price"] >= 0


@pytest.mark.parametrize("change", [{"area_sqft": -5}, {"bedrooms": 50}, {"age_years": "old"}])
def test_bad_input_is_rejected(client, change):
    assert client.post("/predict", json={**HOUSE, **change}).status_code == 422


def test_predictions_are_counted(client):
    client.post("/predict", json=HOUSE)
    assert 'http_requests_total{path="/predict",status="200"}' in client.get("/metrics").text
