
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.services.ai import assistant_service


def make_candidate(org_id):
    return {
        "org_id": str(org_id),
        "document_id": str(uuid4()),
        "version": 1,
        "chunk_index": 0,
        "mongo_chunk_id": str(uuid4()),
        "title": "Test document",
        "text": "The candidate has Python and FastAPI experience.",
        "reranker_score": 2.5,
        "retrieval_sources": ["semantic", "keyword"],
    }


def test_cross_organization_candidate_is_rejected(monkeypatch):
    org_id = uuid4()
    another_org_id = uuid4()

    monkeypatch.setattr(
        assistant_service,
        "authorize_organization_action",
        lambda **kwargs: None,
    )

    monkeypatch.setattr(
        assistant_service,
        "retrieve_hybrid_chunks",
        lambda **kwargs: [
            make_candidate(another_org_id)
        ],
    )

    monkeypatch.setattr(
        assistant_service,
        "rerank_chunks",
        lambda **kwargs: pytest.fail(
            "Cross-organization candidate must not reach reranking."
        ),
    )

    result = assistant_service.ask_organization_assistant(
        db=SimpleNamespace(),
        org_id=org_id,
        current_user=SimpleNamespace(),
        question="What are the candidate's skills?",
    )

    assert result["sources"] == []
    assert result["relevant_count"] == 0
    assert "could not find" in result["answer"].lower()


def test_authorization_happens_before_retrieval(monkeypatch):
    org_id = uuid4()

    def deny_access(**kwargs):
        raise assistant_service.OrganizationAccessDenied(
            "Access denied."
        )

    monkeypatch.setattr(
        assistant_service,
        "authorize_organization_action",
        deny_access,
    )

    monkeypatch.setattr(
        assistant_service,
        "retrieve_hybrid_chunks",
        lambda **kwargs: pytest.fail(
            "Retrieval must not happen before authorization."
        ),
    )

    with pytest.raises(
        assistant_service.OrganizationAccessDenied
    ):
        assistant_service.ask_organization_assistant(
            db=SimpleNamespace(),
            org_id=org_id,
            current_user=SimpleNamespace(),
            question="What are the skills?",
        )


def test_empty_retrieval_returns_safe_answer(monkeypatch):
    org_id = uuid4()

    monkeypatch.setattr(
        assistant_service,
        "authorize_organization_action",
        lambda **kwargs: None,
    )

    monkeypatch.setattr(
        assistant_service,
        "retrieve_hybrid_chunks",
        lambda **kwargs: [],
    )

    result = assistant_service.ask_organization_assistant(
        db=SimpleNamespace(),
        org_id=org_id,
        current_user=SimpleNamespace(),
        question="What are the skills?",
    )

    assert result["sources"] == []
    assert result["citations_used"] == []
    assert result["retrieved_count"] == 0
    assert result["citation_valid"] is True


def test_low_relevance_candidates_are_rejected(monkeypatch):
    org_id = uuid4()
    candidate = make_candidate(org_id)

    monkeypatch.setattr(
        assistant_service,
        "authorize_organization_action",
        lambda **kwargs: None,
    )

    monkeypatch.setattr(
        assistant_service,
        "retrieve_hybrid_chunks",
        lambda **kwargs: [candidate],
    )

    monkeypatch.setattr(
        assistant_service,
        "rerank_chunks",
        lambda **kwargs: [
            {**candidate, "reranker_score": -20.0}
        ],
    )

    result = assistant_service.ask_organization_assistant(
        db=SimpleNamespace(),
        org_id=org_id,
        current_user=SimpleNamespace(),
        question="What are the candidate's skills?",
    )

    assert result["relevant_count"] == 0
    assert result["sources"] == []
