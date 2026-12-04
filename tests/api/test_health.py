
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.main import app
from app.api.v1 import health

client = TestClient(app)

def test_health_endpoint():
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_readiness_endpoint_success(monkeypatch):
    # Mock PostgreSQL connection
    mock_connection = MagicMock()
    mock_connection.__enter__.return_value = mock_connection

    monkeypatch.setattr(
        health.engine,
        "connect",
        lambda: mock_connection
    )

    # Mock MongoDB and Redis
    monkeypatch.setattr(health, "ping_mongodb", lambda: True)
    monkeypatch.setattr(health, "ping_redis", lambda: True)

    response = client.get("/api/v1/ready")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_readiness_endpoint_failure(monkeypatch):
    # PostgreSQL is available
    mock_connection = MagicMock()
    mock_connection.__enter__.return_value = mock_connection

    monkeypatch.setattr(
        health.engine,
        "connect",
        lambda: mock_connection
    )

    # MongoDB is unavailable
    def fail_mongodb():
        raise Exception("MongoDB connection failed")

    monkeypatch.setattr(health, "ping_mongodb", fail_mongodb)
    monkeypatch.setattr(health, "ping_redis", lambda: True)

    response = client.get("/api/v1/ready")

    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"
    assert response.json()["dependencies"]["mongodb"] == "unavailable"
