from fastapi.testclient import TestClient

from app.main import app
from app.api.v1 import health


client = TestClient(app)


def test_qdrant_health_success(monkeypatch):
    monkeypatch.setattr(
        health,
        "check_qdrant_connection",
        lambda: True,
    )

    response = client.get("/api/v1/qdrant")

    assert response.status_code == 200
    assert response.json() == {
        "service": "qdrant",
        "status": "connected",
    }


def test_qdrant_health_failure(monkeypatch):
    monkeypatch.setattr(
        health,
        "check_qdrant_connection",
        lambda: False,
    )

    response = client.get("/api/v1/qdrant")

    assert response.status_code == 503
    assert response.json() == {
        "service": "qdrant",
        "status": "unavailable",
    }