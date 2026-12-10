from uuid import UUID
from unittest.mock import MagicMock

import pytest

from qdrant_client.models import (
    Distance,
    PayloadSchemaType,
)

from app.repositories.vector import qdrant_repository as repo


ORG_ID = UUID("11111111-1111-4111-8111-111111111111")
DOCUMENT_ID = UUID("22222222-2222-4222-8222-222222222222")


def test_generate_vector_point_id_is_deterministic():
    first = repo.generate_vector_point_id(
        ORG_ID,
        DOCUMENT_ID,
        1,
        0,
    )

    second = repo.generate_vector_point_id(
        ORG_ID,
        DOCUMENT_ID,
        1,
        0,
    )

    assert first == second


def test_generate_vector_point_id_changes_for_different_chunks():
    first = repo.generate_vector_point_id(
        ORG_ID,
        DOCUMENT_ID,
        1,
        0,
    )

    second = repo.generate_vector_point_id(
        ORG_ID,
        DOCUMENT_ID,
        1,
        1,
    )

    assert first != second


def test_ensure_collection_creates_collection_and_indexes(monkeypatch):
    mock_client = MagicMock()
    mock_client.collection_exists.return_value = False

    monkeypatch.setattr(
        repo,
        "get_qdrant_client",
        lambda: mock_client,
    )

    repo.ensure_qdrant_collection()

    mock_client.create_collection.assert_called_once()

    assert mock_client.create_payload_index.call_count == 3


def test_ensure_collection_does_not_recreate_existing_collection(
    monkeypatch,
):
    mock_client = MagicMock()
    mock_client.collection_exists.return_value = True

    monkeypatch.setattr(
        repo,
        "get_qdrant_client",
        lambda: mock_client,
    )

    repo.ensure_qdrant_collection()

    mock_client.create_collection.assert_not_called()

    assert mock_client.create_payload_index.call_count == 3


def test_upsert_chunk_vectors(monkeypatch):
    mock_client = MagicMock()

    monkeypatch.setattr(
        repo,
        "get_qdrant_client",
        lambda: mock_client,
    )

    vector = [0.1] * 1024

    inserted = repo.upsert_chunk_vectors(
        org_id=ORG_ID,
        document_id=DOCUMENT_ID,
        version=1,
        chunks=[
            {
                "chunk_index": 0,
                "vector": vector,
                "mongo_chunk_id": "mongo-id-001",
            }
        ],
    )

    assert inserted == 1

    mock_client.upsert.assert_called_once()

    call_kwargs = mock_client.upsert.call_args.kwargs

    point = call_kwargs["points"][0]

    assert point.payload["org_id"] == str(ORG_ID)
    assert point.payload["document_id"] == str(DOCUMENT_ID)
    assert point.payload["version"] == 1
    assert point.payload["chunk_index"] == 0
    assert point.payload["mongo_chunk_id"] == "mongo-id-001"


def test_upsert_rejects_wrong_vector_dimension(monkeypatch):
    mock_client = MagicMock()

    monkeypatch.setattr(
        repo,
        "get_qdrant_client",
        lambda: mock_client,
    )

    with pytest.raises(ValueError, match="Expected 1024 dimensions"):
        repo.upsert_chunk_vectors(
            org_id=ORG_ID,
            document_id=DOCUMENT_ID,
            version=1,
            chunks=[
                {
                    "chunk_index": 0,
                    "vector": [0.1] * 100,
                    "mongo_chunk_id": "mongo-id-001",
                }
            ],
        )

    mock_client.upsert.assert_not_called()


def test_search_requires_organization_filter(monkeypatch):
    mock_client = MagicMock()

    expected_result = MagicMock()
    mock_client.query_points.return_value.points = [expected_result]

    monkeypatch.setattr(
        repo,
        "get_qdrant_client",
        lambda: mock_client,
    )

    results = repo.search_similar_chunks(
        query_vector=[0.1] * 1024,
        org_id=ORG_ID,
        limit=5,
    )

    assert results == [expected_result]

    call_kwargs = mock_client.query_points.call_args.kwargs

    query_filter = call_kwargs["query_filter"]

    assert len(query_filter.must) == 1
    assert query_filter.must[0].key == "org_id"
    assert query_filter.must[0].match.value == str(ORG_ID)


def test_search_can_filter_by_document_and_version(monkeypatch):
    mock_client = MagicMock()
    mock_client.query_points.return_value.points = []

    monkeypatch.setattr(
        repo,
        "get_qdrant_client",
        lambda: mock_client,
    )

    repo.search_similar_chunks(
        query_vector=[0.1] * 1024,
        org_id=ORG_ID,
        document_id=DOCUMENT_ID,
        version=2,
        limit=5,
    )

    query_filter = (
        mock_client.query_points.call_args.kwargs["query_filter"]
    )

    assert len(query_filter.must) == 3

    keys = [condition.key for condition in query_filter.must]

    assert "org_id" in keys
    assert "document_id" in keys
    assert "version" in keys


def test_search_rejects_invalid_limit():
    with pytest.raises(ValueError, match="limit"):
        repo.search_similar_chunks(
            query_vector=[0.1] * 1024,
            org_id=ORG_ID,
            limit=0,
        )


def test_delete_document_version_vectors(monkeypatch):
    mock_client = MagicMock()

    monkeypatch.setattr(
        repo,
        "get_qdrant_client",
        lambda: mock_client,
    )

    repo.delete_document_version_vectors(
        org_id=ORG_ID,
        document_id=DOCUMENT_ID,
        version=1,
    )

    mock_client.delete.assert_called_once()

    query_filter = (
        mock_client.delete.call_args.kwargs["points_selector"]
    )

    assert len(query_filter.must) == 3


def test_delete_document_vectors(monkeypatch):
    mock_client = MagicMock()

    monkeypatch.setattr(
        repo,
        "get_qdrant_client",
        lambda: mock_client,
    )

    repo.delete_document_vectors(
        org_id=ORG_ID,
        document_id=DOCUMENT_ID,
    )

    mock_client.delete.assert_called_once()

    query_filter = (
        mock_client.delete.call_args.kwargs["points_selector"]
    )

    assert len(query_filter.must) == 2


def test_count_document_vectors(monkeypatch):
    mock_client = MagicMock()

    mock_client.count.return_value.count = 7

    monkeypatch.setattr(
        repo,
        "get_qdrant_client",
        lambda: mock_client,
    )

    count = repo.count_document_vectors(
        org_id=ORG_ID,
        document_id=DOCUMENT_ID,
        version=1,
    )

    assert count == 7
    mock_client.count.assert_called_once()