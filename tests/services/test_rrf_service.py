from app.services.ai.rrf_service import (
    reciprocal_rank_fusion,
)


def test_rrf_combines_two_ranked_lists():

    semantic_results = [
        {
            "document_id": "doc-1",
            "version": 1,
            "chunk_index": 0,
            "text": "Semantic result one",
            "retrieval_source": "semantic",
        },
        {
            "document_id": "doc-2",
            "version": 1,
            "chunk_index": 0,
            "text": "Semantic result two",
            "retrieval_source": "semantic",
        },
    ]

    keyword_results = [
        {
            "document_id": "doc-2",
            "version": 1,
            "chunk_index": 0,
            "text": "Keyword result two",
            "retrieval_source": "keyword",
        },
        {
            "document_id": "doc-3",
            "version": 1,
            "chunk_index": 0,
            "text": "Keyword result three",
            "retrieval_source": "keyword",
        },
    ]

    results = reciprocal_rank_fusion(
        ranked_lists=[
            semantic_results,
            keyword_results,
        ],
        k=60,
    )

    assert len(results) == 3

    # doc-2 appears in both result lists and should rank first.
    assert results[0]["document_id"] == "doc-2"

    assert set(results[0]["retrieval_sources"]) == {
        "semantic",
        "keyword",
    }


def test_rrf_empty_lists_return_empty():

    results = reciprocal_rank_fusion(
        ranked_lists=[[], []],
    )

    assert results == []


def test_rrf_rejects_invalid_k():

    try:
        reciprocal_rank_fusion(
            ranked_lists=[[]],
            k=0,
        )
        assert False, "Expected ValueError"

    except ValueError:
        assert True