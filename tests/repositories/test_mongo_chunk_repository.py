
from uuid import uuid4

from app.repositories.mongo import chunk_repository


class FakeCursor:
    def __init__(self, documents=None):
        self.documents = documents or []

    def sort(self, field, direction):
        self.documents.sort(
            key=lambda item: item.get(field, 0),
            reverse=direction == -1,
        )
        return self

    def __iter__(self):
        return iter(self.documents)


class FakeResult:
    def __init__(self, deleted_count=0):
        self.deleted_count = deleted_count


class FakeCollection:
    def __init__(self):
        self.documents = {}
        self.last_filter = None
        self.bulk_operations = []

    def bulk_write(self, operations, ordered=True):
        self.bulk_operations.extend(operations)

        for operation in operations:
            # UpdateOne stores its filter and update internally.
            identity = operation._filter
            update = operation._doc

            existing = self.documents.get(
                (
                    identity["org_id"],
                    identity["document_id"],
                    identity["version"],
                    identity["chunk_index"],
                )
            )

            if existing is None and operation._upsert:
                existing = {}

            if existing is not None:
                existing.update(update["$set"])

                key = (
                    identity["org_id"],
                    identity["document_id"],
                    identity["version"],
                    identity["chunk_index"],
                )

                self.documents[key] = existing

    def delete_many(self, query):
        self.last_filter = query

        deleted = []

        for key, document in list(self.documents.items()):
            if all(
                document.get(field) == value
                for field, value in query.items()
                if field != "chunk_index"
            ):
                chunk_filter = query.get("chunk_index")

                if chunk_filter:
                    if document["chunk_index"] >= chunk_filter["$gte"]:
                        deleted.append(key)
                else:
                    deleted.append(key)

        for key in deleted:
            del self.documents[key]

        return FakeResult(len(deleted))

    def find(self, query):
        self.last_filter = query

        matched = [
            document.copy()
            for document in self.documents.values()
            if all(
                document.get(field) == value
                for field, value in query.items()
            )
        ]

        return FakeCursor(matched)

    def find_one(self, query):
        self.last_filter = query

        for document in self.documents.values():
            if all(
                document.get(field) == value
                for field, value in query.items()
            ):
                return document.copy()

        return None

    def count_documents(self, query):
        return len(list(self.find(query)))


def setup_fake_collection(monkeypatch):
    collection = FakeCollection()

    monkeypatch.setattr(
        chunk_repository,
        "_chunk_collection",
        lambda: collection,
    )

    return collection


def test_save_document_chunks(monkeypatch):
    collection = setup_fake_collection(monkeypatch)

    org_id = uuid4()
    document_id = uuid4()

    chunks = [
        {
            "text": "First chunk",
            "token_count": 100,
            "start_index": 0,
        },
        {
            "text": "Second chunk",
            "token_count": 120,
            "start_index": 500,
        },
    ]

    saved_count = chunk_repository.save_document_chunks(
        org_id,
        document_id,
        1,
        chunks,
    )

    assert saved_count == 2
    assert len(collection.documents) == 2

    first_chunk = chunk_repository.get_document_chunk(
        org_id,
        document_id,
        1,
        0,
    )

    assert first_chunk["text"] == "First chunk"
    assert first_chunk["org_id"] == str(org_id)
    assert first_chunk["document_id"] == str(document_id)


def test_saving_same_chunks_does_not_create_duplicates(monkeypatch):
    collection = setup_fake_collection(monkeypatch)

    org_id = uuid4()
    document_id = uuid4()

    chunks = [
        {
            "text": "First chunk",
            "token_count": 100,
            "start_index": 0,
        }
    ]

    chunk_repository.save_document_chunks(
        org_id,
        document_id,
        1,
        chunks,
    )

    chunk_repository.save_document_chunks(
        org_id,
        document_id,
        1,
        chunks,
    )

    assert len(collection.documents) == 1


def test_save_chunks_removes_old_extra_chunks(monkeypatch):
    collection = setup_fake_collection(monkeypatch)

    org_id = uuid4()
    document_id = uuid4()

    original_chunks = [
        {"text": "First", "token_count": 10, "start_index": 0},
        {"text": "Second", "token_count": 10, "start_index": 20},
        {"text": "Third", "token_count": 10, "start_index": 40},
    ]

    chunk_repository.save_document_chunks(
        org_id,
        document_id,
        1,
        original_chunks,
    )

    updated_chunks = [
        {"text": "First updated", "token_count": 12, "start_index": 0},
        {"text": "Second updated", "token_count": 12, "start_index": 20},
    ]

    chunk_repository.save_document_chunks(
        org_id,
        document_id,
        1,
        updated_chunks,
    )

    assert len(collection.documents) == 2


def test_get_chunks_is_tenant_scoped(monkeypatch):
    collection = setup_fake_collection(monkeypatch)

    org_id = uuid4()
    document_id = uuid4()

    chunk_repository.get_document_chunks(
        org_id,
        document_id,
        version=1,
    )

    assert collection.last_filter == {
        "org_id": str(org_id),
        "document_id": str(document_id),
        "version": 1,
    }


def test_get_chunks_are_sorted(monkeypatch):
    collection = setup_fake_collection(monkeypatch)

    org_id = uuid4()
    document_id = uuid4()

    chunk_repository.save_document_chunks(
        org_id,
        document_id,
        1,
        [
            {"text": "First", "token_count": 1, "start_index": 0},
            {"text": "Second", "token_count": 1, "start_index": 10},
        ],
    )

    chunks = chunk_repository.get_document_chunks(
        org_id,
        document_id,
        version=1,
    )

    assert [chunk["chunk_index"] for chunk in chunks] == [0, 1]


def test_count_chunks(monkeypatch):
    setup_fake_collection(monkeypatch)

    org_id = uuid4()
    document_id = uuid4()

    chunk_repository.save_document_chunks(
        org_id,
        document_id,
        1,
        [
            {"text": "First", "token_count": 1},
            {"text": "Second", "token_count": 1},
        ],
    )

    assert chunk_repository.count_document_chunks(
        org_id,
        document_id,
        version=1,
    ) == 2


def test_delete_chunks_is_tenant_scoped(monkeypatch):
    collection = setup_fake_collection(monkeypatch)

    org_id = uuid4()
    document_id = uuid4()

    chunk_repository.delete_document_chunks(
        org_id,
        document_id,
        version=1,
    )

    assert collection.last_filter == {
        "org_id": str(org_id),
        "document_id": str(document_id),
        "version": 1,
    }


def test_empty_chunk_list_removes_existing_version_chunks(monkeypatch):
    collection = setup_fake_collection(monkeypatch)

    org_id = uuid4()
    document_id = uuid4()

    chunk_repository.save_document_chunks(
        org_id,
        document_id,
        1,
        [
            {"text": "First", "token_count": 1},
        ],
    )

    chunk_repository.save_document_chunks(
        org_id,
        document_id,
        1,
        [],
    )

    assert len(collection.documents) == 0
