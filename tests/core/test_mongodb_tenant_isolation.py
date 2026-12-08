
from uuid import uuid4

from app.repositories.mongo import (
    chunk_repository,
    processing_result_repository,
)


class FakeCursor:
    def sort(self, field, direction):
        return self

    def __iter__(self):
        return iter([])


def test_chunks_query_is_scoped_to_org_and_document(monkeypatch):
    captured = {}

    class FakeCollection:
        def find(self, query):
            captured["query"] = query
            return FakeCursor()

    monkeypatch.setattr(
        chunk_repository,
        "_chunk_collection",
        lambda: FakeCollection(),
    )

    org_id = uuid4()
    document_id = uuid4()

    chunk_repository.get_document_chunks(
        org_id,
        document_id,
    )

    assert captured["query"] == {
        "org_id": str(org_id),
        "document_id": str(document_id),
    }


def test_processing_result_query_is_scoped_to_org_and_document(
    monkeypatch,
):
    captured = {}

    class FakeCollection:
        def find_one(self, query):
            captured["query"] = query
            return None

    monkeypatch.setattr(
        processing_result_repository,
        "_processing_collection",
        lambda: FakeCollection(),
    )

    org_id = uuid4()
    document_id = uuid4()

    processing_result_repository.get_processing_result(
        org_id,
        document_id,
    )

    assert captured["query"] == {
        "org_id": str(org_id),
        "document_id": str(document_id),
    }
