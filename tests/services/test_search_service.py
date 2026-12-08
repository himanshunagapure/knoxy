from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import app.services.search_service as search_service


def test_search_service_returns_results(monkeypatch):

    org_id = uuid4()
    user = SimpleNamespace(id=uuid4())

    now = datetime.now(timezone.utc)

    expected_items = [
        {
            "document_id": uuid4(),
            "title": "Employee Handbook",
            "file_type": "pdf",
            "version": 1,
            "created_at": now,
            "rank": 0.75,
            "snippet": (
                "The <mark>employee</mark> handbook"
            ),
        }
    ]

    monkeypatch.setattr(
        search_service,
        "authorize_organization_action",
        lambda *args, **kwargs: None,
    )

    monkeypatch.setattr(
        search_service.redis_client,
        "get",
        lambda key: None,
    )

    monkeypatch.setattr(
        search_service.redis_client,
        "setex",
        lambda *args, **kwargs: True,
    )

    monkeypatch.setattr(
        search_service,
        "search_documents",
        lambda **kwargs: (expected_items, 1),
    )

    result = search_service.search_organization_documents(
        db=object(),
        org_id=org_id,
        current_user=user,
        query="  employee   handbook ",
        limit=10,
        offset=0,
    )

    assert result["query"] == "employee handbook"

    assert result["total"] == 1

    assert result["has_next"] is False

    assert result["items"][0]["title"] == "Employee Handbook"

    assert (
        result["items"][0]["document_id"]
        == str(expected_items[0]["document_id"])
    )

    assert (
        result["items"][0]["created_at"]
        == now.isoformat()
    )


def test_search_cache_failure_does_not_break_search(
    monkeypatch,
):

    org_id = uuid4()
    user = SimpleNamespace(id=uuid4())

    monkeypatch.setattr(
        search_service,
        "authorize_organization_action",
        lambda *args, **kwargs: None,
    )

    def redis_get_failure(key):
        raise RuntimeError("Redis unavailable")

    monkeypatch.setattr(
        search_service.redis_client,
        "get",
        redis_get_failure,
    )

    monkeypatch.setattr(
        search_service,
        "search_documents",
        lambda **kwargs: ([], 0),
    )

    monkeypatch.setattr(
        search_service.redis_client,
        "setex",
        lambda *args, **kwargs: True,
    )

    result = search_service.search_organization_documents(
        db=object(),
        org_id=org_id,
        current_user=user,
        query="missing term",
        limit=20,
        offset=0,
    )

    assert result["items"] == []

    assert result["total"] == 0

    assert result["has_next"] is False