'''
This measures retrieval quality using three standard information-retrieval metrics:
- Recall@K: How many relevant chunks were retrieved within the first K results?
- MRR: How high was the first relevant result?
- nDCG@K: How well were relevant results ranked, giving more weight to higher positions?
'''
import math
from typing import Any


def recall_at_k(
    retrieved: list[str],
    relevant: set[str],
    k: int = 5,
) -> float:
    if k < 1:
        raise ValueError("k must be >= 1.")

    if not relevant:
        return 0.0

    found = set(retrieved[:k]).intersection(relevant)

    return len(found) / len(relevant)


def reciprocal_rank(
    retrieved: list[str],
    relevant: set[str],
) -> float:
    for rank, item in enumerate(retrieved, start=1):
        if item in relevant:
            return 1.0 / rank

    return 0.0


def ndcg_at_k(
    retrieved: list[str],
    relevant: set[str],
    k: int = 5,
) -> float:
    if k < 1:
        raise ValueError("k must be >= 1.")

    if not relevant:
        return 0.0

    dcg = 0.0

    for rank, item in enumerate(retrieved[:k], start=1):
        relevance = 1 if item in relevant else 0

        dcg += relevance / math.log2(rank + 1)

    ideal_relevant_count = min(len(relevant), k)

    ideal_dcg = sum(
        1.0 / math.log2(rank + 1)
        for rank in range(1, ideal_relevant_count + 1)
    )

    if ideal_dcg == 0:
        return 0.0

    return dcg / ideal_dcg


def evaluate_retrieval(
    retrieved: list[str],
    relevant: set[str],
    k: int = 5,
) -> dict[str, float]:

    return {
        f"recall@{k}": round(
            recall_at_k(retrieved, relevant, k),
            4,
        ),
        "mrr": round(
            reciprocal_rank(retrieved, relevant),
            4,
        ),
        f"ndcg@{k}": round(
            ndcg_at_k(retrieved, relevant, k),
            4,
        ),
    }


def evaluate_dataset(
    examples: list[dict[str, Any]],
    k: int = 5,
) -> dict[str, Any]:
    """
    Calculate average retrieval metrics across labelled questions.

    Each example:
        {
            "retrieved": ["chunk-1", "chunk-2"],
            "relevant": ["chunk-2"]
        }
    """

    if not examples:
        raise ValueError("Evaluation dataset cannot be empty.")

    results = []

    for example in examples:

        metrics = evaluate_retrieval(
            retrieved=example["retrieved"],
            relevant=set(example["relevant"]),
            k=k,
        )

        results.append(metrics)

    metric_names = results[0].keys()

    averages = {
        name: round(
            sum(result[name] for result in results) / len(results),
            4,
        )
        for name in metric_names
    }

    return {
        "total_questions": len(examples),
        "metrics": averages,
        "individual_results": results,
    }


def evaluate_answer_quality(
    evaluations: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Summarize human-reviewed answer quality.

    Each evaluation must contain:
        relevance_score: 1..5
        factual_correctness_score: 1..5
        citation_support_score: 1..5

    These scores must be assigned after reviewing the answer
    and its actual source passages.
    """

    if not evaluations:
        raise ValueError("Answer evaluation dataset cannot be empty.")

    fields = (
        "relevance_score",
        "factual_correctness_score",
        "citation_support_score",
    )

    totals = {field: 0 for field in fields}

    for evaluation in evaluations:
        for field in fields:
            score = evaluation[field]

            if not isinstance(score, (int, float)) or not 1 <= score <= 5:
                raise ValueError(
                    f"{field} must be between 1 and 5."
                )

            totals[field] += score

    averages = {
        field: round(total / len(evaluations), 2)
        for field, total in totals.items()
    }

    return {
        "total_evaluations": len(evaluations),
        "average_scores": averages,
    }
