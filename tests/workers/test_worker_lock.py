from uuid import uuid4

from app.core import worker_lock


def test_lock_key_is_stable_and_does_not_expose_ids():
    org_id = uuid4()
    document_id = uuid4()

    first = worker_lock.build_document_lock_key(org_id, document_id, 1)
    second = worker_lock.build_document_lock_key(org_id, document_id, 1)

    assert first == second
    assert str(org_id) not in first
    assert str(document_id) not in first


def test_acquire_lock_returns_none_when_another_worker_owns_it(monkeypatch):
    monkeypatch.setattr(worker_lock.redis_client, "set", lambda *a, **k: None)

    result = worker_lock.acquire_document_lock(uuid4(), uuid4(), 1)

    assert result is None


def test_release_uses_compare_and_delete_script(monkeypatch):
    calls = []
    monkeypatch.setattr(
        worker_lock.redis_client,
        "eval",
        lambda *args: calls.append(args),
    )

    worker_lock.release_document_lock(("some-key", "owner-token"))

    assert calls
    assert calls[0][1:] == (1, "some-key", "owner-token")
