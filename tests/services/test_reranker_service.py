from unittest.mock import MagicMock

import pytest

from app.services.ai import reranker_service


def test_rerank_chunks_orders_by_score(monkeypatch):

    fake_reranker = MagicMock()

    fake_reranker.compute_score.return_value = [
        0.2,
        0.9,
    ]

    monkeypatch.setattr(
        reranker_service,
        "get_reranker",
        lambda: fake_reranker,
    )

    chunks = [
        {
            "document_id": "doc-1",
            "version": 1,
            "chunk_index": 0,
            "text": "First passage",
        },
        {
            "document_id": "doc-2",
            "version": 1,
            "chunk_index": 0,
            "text": "Second passage",
        },
    ]

    results = reranker_service.rerank_chunks(
        query="What are the skills?",
        chunks=chunks,
    )

    assert results[0]["document_id"] == "doc-2"
    assert results[0]["reranker_score"] == 0.9

    assert results[1]["document_id"] == "doc-1"
    assert results[1]["reranker_score"] == 0.2


def test_rerank_empty_chunks():

    results = reranker_service.rerank_chunks(
        query="What are the skills?",
        chunks=[],
    )

    assert results == []


def test_rerank_rejects_empty_query():

    with pytest.raises(ValueError):
        reranker_service.rerank_chunks(
            query="",
            chunks=[],
        )