from uuid import uuid4

import pytest

from app.workers import embedding


class FakeSession:

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def test_process_document_embeddings(monkeypatch):
    org_id = uuid4()
    document_id = uuid4()

    statuses = []
    saved_vectors = []

    monkeypatch.setattr(
        embedding,
        "SessionLocal",
        FakeSession,
    )

    monkeypatch.setattr(
        embedding,
        "get_document_processing_context",
        lambda **kwargs: {
            "document_id": document_id,
            "org_id": org_id,
            "document_status": "ready",
            "version": 1,
            "title": "Embedding Test",
        },
    )

    monkeypatch.setattr(
        embedding,
        "get_document_chunks",
        lambda **kwargs: [
            {
                "_id": "mongo-chunk-001",
                "chunk_index": 0,
                "text": "Knoxy document management",
                "token_count": 4,
            },
            {
                "_id": "mongo-chunk-002",
                "chunk_index": 1,
                "text": "Knoxy semantic search",
                "token_count": 4,
            },
        ],
    )

    monkeypatch.setattr(
        embedding,
        "embed_texts",
        lambda texts: [
            [0.1] * 1024
            for _ in texts
        ],
    )

    monkeypatch.setattr(
        embedding,
        "delete_document_version_vectors",
        lambda **kwargs: None,
    )

    monkeypatch.setattr(
        embedding,
        "upsert_chunk_vectors",
        lambda **kwargs: saved_vectors.extend(
            kwargs["chunks"]
        ),
    )

    monkeypatch.setattr(
        embedding,
        "count_document_vectors",
        lambda **kwargs: 2,
    )

    monkeypatch.setattr(
        embedding,
        "update_embedding_job",
        lambda **kwargs: statuses.append(kwargs["status"]),
    )

    result = embedding.process_document_embeddings({
        "org_id": str(org_id),
        "document_id": str(document_id),
        "version": 1,
    })

    assert result["status"] == "completed"
    assert result["indexed_chunks"] == 2
    assert len(saved_vectors) == 2
    assert statuses == ["processing", "completed"]


def test_embedding_worker_rejects_invalid_payload():
    with pytest.raises(embedding.EmbeddingPayloadError):
        embedding.process_document_embeddings({
            "org_id": "invalid",
        })


def test_embedding_worker_rejects_document_not_ready(monkeypatch):
    org_id = uuid4()
    document_id = uuid4()

    monkeypatch.setattr(
        embedding,
        "SessionLocal",
        FakeSession,
    )

    monkeypatch.setattr(
        embedding,
        "get_document_processing_context",
        lambda **kwargs: {
            "document_status": "processing",
        },
    )

    monkeypatch.setattr(
        embedding,
        "update_embedding_job",
        lambda **kwargs: None,
    )

    with pytest.raises(ValueError, match="must be ready"):
        embedding.process_document_embeddings({
            "org_id": str(org_id),
            "document_id": str(document_id),
            "version": 1,
        })


def test_embedding_worker_rejects_missing_chunks(monkeypatch):
    org_id = uuid4()
    document_id = uuid4()

    monkeypatch.setattr(
        embedding,
        "SessionLocal",
        FakeSession,
    )

    monkeypatch.setattr(
        embedding,
        "get_document_processing_context",
        lambda **kwargs: {
            "document_status": "ready",
        },
    )

    monkeypatch.setattr(
        embedding,
        "get_document_chunks",
        lambda **kwargs: [],
    )

    monkeypatch.setattr(
        embedding,
        "update_embedding_job",
        lambda **kwargs: None,
    )

    with pytest.raises(ValueError, match="No MongoDB chunks"):
        embedding.process_document_embeddings({
            "org_id": str(org_id),
            "document_id": str(document_id),
            "version": 1,
        })