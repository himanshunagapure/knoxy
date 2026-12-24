from datetime import datetime, timezone
from uuid import uuid4

import pytest

from app.workers import ingest
from app.core.queue import embedding_queue

class FakeSession:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def commit(self):
        pass


def test_process_document_runs_full_pipeline(monkeypatch):
    org_id = uuid4()
    document_id = uuid4()
    lock = ("lock-key", "token")
    saved = {}
    search_indexed = {}

    monkeypatch.setattr(
        ingest,
        "upsert_document_search_content",
        lambda **kwargs: search_indexed.update(kwargs),
    )
    monkeypatch.setattr(ingest, "acquire_document_lock", lambda *a: lock)
    monkeypatch.setattr(ingest, "release_document_lock", lambda value: None)
    monkeypatch.setattr(ingest, "SessionLocal", FakeSession)
    monkeypatch.setattr(
        ingest,
        "get_processing_result",
        lambda *a: None,
    )
    monkeypatch.setattr(
        ingest,
        "get_document_processing_context",
        lambda **kwargs: {
            "document_id": document_id,
            "org_id": org_id,
            "title": "Ingestion Test Document",
            "file_type": "txt",
            "document_status": "pending",
            "version": 1,
            "storage_path": "org/doc/file.txt",
            "size_bytes": 50,
        },
    )
    monkeypatch.setattr(
        ingest,
        "update_document_processing_status",
        lambda **kwargs: True,
    )
    monkeypatch.setattr(
        ingest,
        "extract_document_text",
        lambda **kwargs: "Knoxy ingestion test text",
    )
    monkeypatch.setattr(
        ingest,
        "chunk_text",
        lambda text: [
            {
                "chunk_index": 0,
                "text": text,
                "token_count": 5,
                "start_index": 0,
            }
        ],
    )
    monkeypatch.setattr(ingest, "count_tokens", lambda text: 5)
    monkeypatch.setattr(
        ingest,
        "save_document_chunks",
        lambda **kwargs: 1,
    )
    monkeypatch.setattr(
        ingest,
        "save_processing_result",
        lambda org, doc, result: saved.update(result),
    )
    monkeypatch.setattr(ingest, "enqueue_document_graph", lambda **kwargs: True)
    monkeypatch.setattr(
        ingest,
        "enqueue_document_embedding",
        lambda **kwargs: True,
    )
    result = ingest.process_document(
        {
            "org_id": str(org_id),
            "document_id": str(document_id),
            "version": 1,
            "_outbox_event_id": "event-123",
        }
    )

    assert result["status"] == "completed"
    assert result["chunk_count"] == 1
    assert saved["status"] == "completed"
    assert saved["event_id"] == "event-123"

    # Verify that extracted content was sent to the search index
    assert search_indexed["org_id"] == org_id
    assert search_indexed["document_id"] == document_id
    assert search_indexed["version"] == 1
    assert search_indexed["title"] == "Ingestion Test Document"
    assert search_indexed["content"] == "Knoxy ingestion test text"


def test_duplicate_job_skips_when_lock_is_held(monkeypatch):
    org_id = uuid4()
    document_id = uuid4()

    monkeypatch.setattr(ingest, "acquire_document_lock", lambda *a: None)

    result = ingest.process_document(
        {
            "org_id": str(org_id),
            "document_id": str(document_id),
            "version": 1,
        }
    )

    assert result["status"] == "skipped"
    assert result["reason"] == "already_processing"


def test_completed_version_is_idempotent(monkeypatch):
    org_id = uuid4()
    document_id = uuid4()
    released = []

    monkeypatch.setattr(
        ingest,
        "acquire_document_lock",
        lambda *a: ("key", "token"),
    )
    monkeypatch.setattr(
        ingest,
        "release_document_lock",
        lambda value: released.append(value),
    )
    monkeypatch.setattr(ingest, "SessionLocal", FakeSession)
    monkeypatch.setattr(
        ingest,
        "get_processing_result",
        lambda *a: {"status": "completed", "version": 1},
    )
    monkeypatch.setattr(
        ingest,
        "update_document_processing_status",
        lambda **kwargs: True,
    )
    monkeypatch.setattr(ingest, "enqueue_document_graph", lambda **kwargs: True)
    monkeypatch.setattr(
        ingest,
        "enqueue_document_embedding",
        lambda **kwargs: True,
    )
    result = ingest.process_document(
        {
            "org_id": str(org_id),
            "document_id": str(document_id),
            "version": 1,
        }
    )

    assert result["reason"] == "already_completed"
    assert released == [("key", "token")]


def test_invalid_payload_is_rejected():
    with pytest.raises(ingest.IngestionPayloadError):
        ingest.process_document({"org_id": "not-a-uuid"})
