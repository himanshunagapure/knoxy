
from uuid import uuid4

from app.core import mongodb


class FakeCursor:
    def __init__(self, docs=None):
        self._docs = list(docs) if docs is not None else []

    def sort(self, *args, **kwargs):
        return self

    def __iter__(self):
        return iter(self._docs)


class FakeCollection:
    def __init__(self):
        self.last_filter = None

    def find(self, query):
        self.last_filter = query
        return FakeCursor()

    def find_one(self, query):
        self.last_filter = query
        return None


class FakeDatabase:
    def __init__(self):
        self.collections = {}

    def __getitem__(self, name):
        if name not in self.collections:
            self.collections[name] = FakeCollection()

        return self.collections[name]


def test_chunks_query_is_scoped_to_org_and_document(monkeypatch):
    fake_db = FakeDatabase()

    monkeypatch.setattr(mongodb, "mongo_db", fake_db)

    org_id = uuid4()
    document_id = uuid4()

    mongodb.get_document_chunks(
        org_id=org_id,
        document_id=document_id,
    )

    query = fake_db["chunks"].last_filter

    assert query["org_id"] == str(org_id)
    assert query["document_id"] == str(document_id)


def test_processing_result_query_is_scoped_to_org_and_document(
    monkeypatch,
):
    fake_db = FakeDatabase()

    monkeypatch.setattr(mongodb, "mongo_db", fake_db)

    org_id = uuid4()
    document_id = uuid4()

    mongodb.get_processing_result(
        org_id=org_id,
        document_id=document_id,
    )

    query = fake_db["processing_results"].last_filter

    assert query["org_id"] == str(org_id)
    assert query["document_id"] == str(document_id)
