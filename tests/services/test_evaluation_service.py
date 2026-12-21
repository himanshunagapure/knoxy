
import pytest

from app.services.ai.evaluation_service import (
    recall_at_k,
    reciprocal_rank,
    ndcg_at_k,
    evaluate_retrieval,
    evaluate_dataset,
)


def test_recall_at_k():
    retrieved = ["A", "B", "C"]
    relevant = {"B", "C", "D"}

    assert recall_at_k(retrieved, relevant, k=3) == pytest.approx(2 / 3)


def test_reciprocal_rank():
    retrieved = ["A", "B", "C"]
    relevant = {"B", "C"}

    assert reciprocal_rank(retrieved, relevant) == 0.5


def test_reciprocal_rank_no_relevant_result():
    assert reciprocal_rank(["A", "B"], {"C"}) == 0.0


def test_ndcg_perfect_ranking():
    retrieved = ["A", "B", "C"]
    relevant = {"A", "B"}

    assert ndcg_at_k(retrieved, relevant, k=3) == pytest.approx(1.0)


def test_ndcg_reversed_ranking():
    retrieved = ["C", "B", "A"]
    relevant = {"A", "B"}

    assert ndcg_at_k(retrieved, relevant, k=3) < 1.0


def test_evaluate_retrieval():
    result = evaluate_retrieval(
        retrieved=["A", "B", "C"],
        relevant={"A", "B"},
        k=3,
    )

    assert result["recall@3"] == 1.0
    assert result["mrr"] == 1.0
    assert result["ndcg@3"] == 1.0


def test_evaluate_dataset():
    examples = [
        {
            "retrieved": ["A", "B"],
            "relevant": ["A"],
        },
        {
            "retrieved": ["C", "D"],
            "relevant": ["C"],
        },
    ]

    result = evaluate_dataset(examples, k=2)

    assert result["total_questions"] == 2
    assert result["metrics"]["recall@2"] == 1.0


def test_evaluation_rejects_empty_dataset():
    with pytest.raises(ValueError):
        evaluate_dataset([], k=5)


def test_recall_rejects_invalid_k():
    with pytest.raises(ValueError):
        recall_at_k(["A"], {"A"}, k=0)


def test_evaluate_answer_quality():
    from app.services.ai.evaluation_service import (
        evaluate_answer_quality,
    )

    result = evaluate_answer_quality([
        {
            "relevance_score": 5,
            "factual_correctness_score": 4,
            "citation_support_score": 5,
        },
        {
            "relevance_score": 3,
            "factual_correctness_score": 4,
            "citation_support_score": 3,
        },
    ])

    assert result["total_evaluations"] == 2

    assert result["average_scores"] == {
        "relevance_score": 4.0,
        "factual_correctness_score": 4.0,
        "citation_support_score": 4.0,
    }
