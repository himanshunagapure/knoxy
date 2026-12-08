
from uuid import uuid4

from app.repositories.mongo import processing_result_repository


class FakeResult:
    def __init__(self, deleted_count=0):
        self.deleted_count = deleted_count


class FakeCollection:
    def __init__(self):
        self.document = None
        self.last_filter = None
        self.last_update = None
        self.last_upsert = None

    def update_one(self, query, update, upsert=False):
        self.last_filter = query
        self.last_update = update
        self.last_upsert = upsert

        if self.document is None and upsert:
            self.document = {}

        if self.document is not None:
            self.document.update(update.get("$set", {}))

            for key, value in update.get("$setOnInsert", {}).items():
                self.document.setdefault(key, value)

    def find_one(self, query):
        self.last_filter = query

        if self.document is None:
            return None

        if all(
            self.document.get(key) == value
            for key, value in query.items()
        ):
            return self.document.copy()

        return None

    def delete_one(self, query):
        self.last_filter = query

        if self.document is not None and all(
            self.document.get(key) == value
            for key, value in query.items()
        ):
            self.document = None
            return FakeResult(1)

        return FakeResult(0)


def setup_fake_collection(monkeypatch):
    collection = FakeCollection()

    monkeypatch.setattr(
        processing_result_repository,
        "_processing_collection",
        lambda: collection,
    )

    return collection


def test_save_processing_result(monkeypatch):
    collection = setup_fake_collection(monkeypatch)

    org_id = uuid4()
    document_id = uuid4()

    processing_result_repository.save_processing_result(
        org_id,
        document_id,
        {
            "status": "completed",
            "page_count": 5,
            "word_count": 1000,
            "chunk_count": 3,
            "errors": [],
        },
    )

    assert collection.last_upsert is True

    assert collection.last_filter == {
        "org_id": str(org_id),
        "document_id": str(document_id),
    }

    assert collection.document["status"] == "completed"
    assert collection.document["chunk_count"] == 3


def test_get_processing_result_is_tenant_scoped(monkeypatch):
    collection = setup_fake_collection(monkeypatch)

    org_id = uuid4()
    document_id = uuid4()

    collection.document = {
        "org_id": str(org_id),
        "document_id": str(document_id),
        "status": "completed",
    }

    result = processing_result_repository.get_processing_result(
        org_id,
        document_id,
    )

    assert result["status"] == "completed"

    assert collection.last_filter == {
        "org_id": str(org_id),
        "document_id": str(document_id),
    }


def test_other_organization_cannot_read_processing_result(monkeypatch):
    collection = setup_fake_collection(monkeypatch)

    org_id = uuid4()
    another_org_id = uuid4()
    document_id = uuid4()

    collection.document = {
        "org_id": str(org_id),
        "document_id": str(document_id),
        "status": "completed",
    }

    result = processing_result_repository.get_processing_result(
        another_org_id,
        document_id,
    )

    assert result is None


def test_delete_processing_result_is_tenant_scoped(monkeypatch):
    collection = setup_fake_collection(monkeypatch)

    org_id = uuid4()
    document_id = uuid4()

    deleted_count = (
        processing_result_repository.delete_processing_result(
            org_id,
            document_id,
        )
    )

    assert deleted_count == 0

    assert collection.last_filter == {
        "org_id": str(org_id),
        "document_id": str(document_id),
    }

