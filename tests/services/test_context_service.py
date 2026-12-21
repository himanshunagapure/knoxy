
from app.services.ai.context_service import build_llm_context


def test_context_assigns_source_ids():
    chunks = [
        {
            "document_id": "doc-1",
            "title": "Resume",
            "version": 1,
            "chunk_index": 0,
            "text": "Python and FastAPI experience.",
        },
        {
            "document_id": "doc-2",
            "title": "Profile",
            "version": 1,
            "chunk_index": 0,
            "text": "PostgreSQL experience.",
        },
    ]

    context, included = build_llm_context(chunks)

    assert "[S1]" in context
    assert "[S2]" in context
    assert included[0]["citation_id"] == "S1"
    assert included[1]["citation_id"] == "S2"


def test_context_skips_empty_chunks():
    chunks = [
        {
            "document_id": "doc-1",
            "title": "Empty",
            "version": 1,
            "chunk_index": 0,
            "text": "   ",
        },
        {
            "document_id": "doc-2",
            "title": "Valid",
            "version": 1,
            "chunk_index": 0,
            "text": "Valid document content.",
        },
    ]

    context, included = build_llm_context(chunks)

    assert len(included) == 1
    assert included[0]["citation_id"] == "S1"
    assert "[S1]" in context
    assert "[S2]" not in context
