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
