"""Cookie auth flow. """

from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import fakeredis
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1 import auth
from app.core import refresh_sessions
from app.core.config import settings
from app.core.postgres import get_db
from app.core.security import hash_password
from app.services import auth_service

COOKIE = settings.refresh_cookie_name
CREDENTIALS = {"email": "a@example.com", "password": "password123"}


@pytest.fixture
def client(monkeypatch):
    user = SimpleNamespace(
        id=uuid4(),
        email=CREDENTIALS["email"],
        hashed_password=hash_password(CREDENTIALS["password"]),
        created_at=datetime.now(timezone.utc),
    )
    monkeypatch.setattr(auth_service, "get_user_by_email", lambda db, email: user)
    monkeypatch.setattr(
        refresh_sessions, "redis_client", fakeredis.FakeRedis(decode_responses=True)
    )
    monkeypatch.setattr(settings, "jwt_secret_key", "x" * 40)

    app = FastAPI()
    app.include_router(auth.router, prefix="/api/v1/auth")
    app.dependency_overrides[get_db] = lambda: None
    # https so that the client sends Secure cookies back
    return TestClient(app, base_url="https://testserver")


def test_login_sets_httponly_cookie_and_hides_refresh_token(client):
    res = client.post("/api/v1/auth/login", json=CREDENTIALS)

    assert res.status_code == 200
    assert "refresh_token" not in res.json()
    header = res.headers["set-cookie"].lower()
    for flag in ("httponly", "secure", "samesite=strict", "path=/api/v1/auth"):
        assert flag in header


def test_refresh_rotates_and_reuse_revokes_family(client):
    client.post("/api/v1/auth/login", json=CREDENTIALS)
    first = client.cookies[COOKIE]

    res = client.post("/api/v1/auth/refresh")
    assert res.status_code == 200
    assert "refresh_token" not in res.json()
    second = client.cookies[COOKIE]
    assert second != first

    for token in (first, second):  # replay, then the revoked successor
        client.cookies.clear()
        res = client.post(
            "/api/v1/auth/refresh", headers={"Cookie": f"{COOKIE}={token}"}
        )
        assert res.status_code == 401
        assert "max-age=0" in res.headers["set-cookie"].lower()


def test_logout_revokes_and_is_idempotent(client):
    client.post("/api/v1/auth/login", json=CREDENTIALS)
    token = client.cookies[COOKIE]

    assert client.post("/api/v1/auth/logout").status_code == 200
    assert COOKIE not in client.cookies
    assert client.post("/api/v1/auth/logout").status_code == 200
    res = client.post("/api/v1/auth/refresh", headers={"Cookie": f"{COOKIE}={token}"})
    assert res.status_code == 401


def test_untrusted_origin_is_rejected(client):
    client.post("/api/v1/auth/login", json=CREDENTIALS)
    headers = {"Origin": "https://evil.example"}

    for path in ("refresh", "logout"):
        assert client.post(f"/api/v1/auth/{path}", headers=headers).status_code == 403
    assert client.post("/api/v1/auth/refresh").status_code == 200
