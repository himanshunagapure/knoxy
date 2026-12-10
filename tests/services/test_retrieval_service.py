from types import SimpleNamespace
from uuid import uuid4

from app.services.ai import retrieval_service


def test_retrieve_semantic_chunks(monkeypatch):
    org_id = uuid4()
    document_id = uuid4()

    mongo_id = "507f1f77bcf86cd799439011"

    point = SimpleNamespace(
        id="qdrant-point-001",
        score=0.92,
        payload={
            "org_id": str(org_id),
            "document_id": str(document_id),
            "version": 1,
            "chunk_index": 0,
            "mongo_chunk_id": mongo_id,
        },
    )

    monkeypatch.setattr(
        retrieval_service,
        "embed_query",
        lambda query: [0.1] * 1024,
    )

    monkeypatch.setattr(
        retrieval_service,
        "search_similar_chunks",
        lambda **kwargs: [point],
    )

    monkeypatch.setattr(
        retrieval_service,
        "get_chunks_by_mongo_ids",
        lambda **kwargs: [
            {
                "_id": mongo_id,
                "org_id": str(org_id),
                "document_id": str(document_id),
                "version": 1,
                "chunk_index": 0,
                "text": "Knoxy manages enterprise documents.",
                "token_count": 8,
                "start_index": 0,
            }
        ],
    )

    results = retrieval_service.retrieve_semantic_chunks(
        query="What does Knoxy manage?",
        org_id=org_id,
        limit=5,
    )

    assert len(results) == 1

    assert results[0]["document_id"] == str(document_id)
    assert results[0]["text"] == "Knoxy manages enterprise documents."
    assert results[0]["score"] == 0.92


def test_retrieve_semantic_chunks_returns_empty_when_no_results(
    monkeypatch,
):
    org_id = uuid4()

    monkeypatch.setattr(
        retrieval_service,
        "embed_query",
        lambda query: [0.1] * 1024,
    )

    monkeypatch.setattr(
        retrieval_service,
        "search_similar_chunks",
        lambda **kwargs: [],
    )

    results = retrieval_service.retrieve_semantic_chunks(
        query="Unknown information",
        org_id=org_id,
    )

    assert results == []


def test_retrieve_semantic_chunks_rejects_empty_query():
    import pytest

    with pytest.raises(ValueError):
        retrieval_service.retrieve_semantic_chunks(
            query=" ",
            org_id=uuid4(),
        )