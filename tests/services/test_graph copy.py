from uuid import uuid4

from app.services.ai import assistant_service, graph_retrieval_service
from app.services.ai.graph_extraction_service import Extraction, merge
from app.services.ai.graph_text import normalize


def test_normalize_matches_whole_words_only():
    assert normalize("Java") not in normalize("I like JavaScript")
    assert normalize("C++") in normalize("Who knows C++?")


def test_merge_reuses_entities_and_rejects_bad_chunk_ids():
    registry = {}
    batch = [{"_id": "m1", "chunk_index": 0}]
    result = Extraction(
        entities=[
            {"ref": "N1", "name": "Asha Rao", "type": "Person", "aliases": ["Asha"], "chunk_ids": ["C0"]},
            {"ref": "N2", "name": "Atlas", "type": "Project", "aliases": [], "chunk_ids": ["C0"]},
        ],
        relations=[
            {"source_ref": "N1", "type": "WORKED_ON", "target_ref": "N2", "chunk_id": "C0"},
            {"source_ref": "N1", "type": "USES", "target_ref": "N2", "chunk_id": "C99"},
        ],
    )
    _, _, relations = merge(registry, result, batch)
    assert [r["chunk_id"] for r in relations] == ["m1"]

    later = Extraction(
        entities=[{"ref": "E1", "name": "Asha", "type": "Person", "aliases": [], "chunk_ids": ["C0"]}],
        relations=[],
    )
    merge(registry, later, batch)
    assert len(registry) == 2


def test_graph_failure_returns_no_chunks(monkeypatch):
    monkeypatch.setattr(graph_retrieval_service.settings, "graph_enabled", True)

    def boom(*args):
        raise ConnectionError("paused")

    monkeypatch.setattr(graph_retrieval_service.graph_repository, "find_entity_keys", boom)
    assert graph_retrieval_service.retrieve_graph_chunks("Kafka?", uuid4()) == []


def test_graph_hits_keep_reserved_slots():
    relevant = [{"id": i, "retrieval_sources": ["semantic"]} for i in range(10)]
    linked = {"id": "g", "retrieval_sources": ["graph"]}
    selected = assistant_service._select_chunks(relevant + [linked], relevant)
    assert linked in selected
    assert len(selected) == assistant_service.settings.rag_result_limit


# ---- pipeline status shown on the Documents page ----
from app.services import pipeline_status_service as ps


def test_ai_assistant_needs_embedding_and_treats_graph_as_extra():
    assert ps.ai_assistant_status("ready", "completed", "completed") == "ready"
    assert ps.ai_assistant_status("ready", "completed", "disabled") == "ready"
    assert ps.ai_assistant_status("ready", "completed", "processing") == "ready_without_graph"
    assert ps.ai_assistant_status("ready", "processing", "completed") == "not_ready"
    assert ps.ai_assistant_status("processing", "completed", "completed") == "not_ready"


def test_status_labels(monkeypatch):
    monkeypatch.setattr(ps.settings, "graph_enabled", True)
    assert ps.embedding_status(None) == "not_started"
    assert ps.embedding_status({"status": "pending"}) == "queued"
    assert ps.graph_status(None) == "not_started"
    assert ps.graph_status({"status": "failed"}) == "failed"
    monkeypatch.setattr(ps.settings, "graph_enabled", False)
    assert ps.graph_status({"status": "completed"}) == "disabled"


def test_add_pipeline_status_joins_jobs_by_document_and_version(monkeypatch):
    from datetime import datetime, timezone
    from types import SimpleNamespace

    monkeypatch.setattr(ps.settings, "graph_enabled", True)
    org, doc_id = uuid4(), uuid4()
    doc = SimpleNamespace(
        id=doc_id, org_id=org, title="T", file_type="txt", status="ready",
        created_by=uuid4(), created_at=datetime.now(timezone.utc), version=2,
    )
    rows = {
        "embedding_jobs": [
            {"document_id": str(doc_id), "version": 1, "status": "failed"},
            {"document_id": str(doc_id), "version": 2, "status": "completed"},
        ],
        "graph_jobs": [{
            "document_id": str(doc_id), "version": 2, "status": "processing",
            "chunks_done": 8, "chunks_total": 20,
        }],
    }
    monkeypatch.setattr(
        ps, "get_mongo_collection",
        lambda name: SimpleNamespace(find=lambda query: rows[name]),
    )
    item = ps.add_pipeline_status(org, [doc])[0]
    assert item["embedding_status"] == "completed"  # version 1 is ignored
    assert item["graph_status"] == "processing"
    assert (item["graph_chunks_done"], item["graph_chunks_total"]) == (8, 20)
    assert item["ai_assistant"] == "ready_without_graph"


def test_status_failure_does_not_break_the_list(monkeypatch):
    from datetime import datetime, timezone
    from types import SimpleNamespace

    doc = SimpleNamespace(
        id=uuid4(), org_id=uuid4(), title="T", file_type="txt", status="ready",
        created_by=uuid4(), created_at=datetime.now(timezone.utc), version=1,
    )

    def boom(name):
        raise ConnectionError("mongo down")

    monkeypatch.setattr(ps, "get_mongo_collection", boom)
    assert ps.add_pipeline_status(uuid4(), [doc])[0]["ai_assistant"] == "unknown"
