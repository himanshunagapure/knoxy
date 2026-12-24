# Reciprocal Rank Fusion combines rankings from different retrieval systems. (such as keyword search and vector similarity search) into a single ranked list using rank positions (1, 2, 3, ...) rather than raw scores.
# It does not compare their raw similarity scores directly. Because different retrievers produce incomparable scores (for example, BM25 or ts_rank vs. cosine similarity), rank-based fusion avoids manual score normalization.

from typing import Any


def reciprocal_rank_fusion(
    ranked_lists: list[list[dict[str, Any]]],
    k: int = 60,
) -> list[dict[str, Any]]:
    """
    Combine multiple ranked result lists using RRF.

    Each item must contain:
        document_id
        version
        chunk_index

    The identity of a chunk is:
        document_id + version + chunk_index
    """

    if k < 1:
        raise ValueError("k must be >= 1.")

    fused: dict[str, dict[str, Any]] = {}

    for ranked_list in ranked_lists:

        for rank, item in enumerate(ranked_list, start=1):

            key = (
                f"{item['document_id']}:"
                f"{item['version']}:"
                f"{item['chunk_index']}"
            )

            if key not in fused:
                fused[key] = {
                    **item,
                    "rrf_score": 0.0,
                    "retrieval_sources": [],
                }

            fused[key]["rrf_score"] += 1.0 / (k + rank)

            source = item.get("retrieval_source")

            if source and source not in fused[key]["retrieval_sources"]:
                fused[key]["retrieval_sources"].append(source)

    return sorted(
        fused.values(),
        key=lambda item: item["rrf_score"],
        reverse=True,
    )

"""
Step-by-Step Example

Suppose k = 60 and two retrievers return ranked chunks:

List 1 (fts):
- Rank 1: doc1, version 1, chunk 0 (retrieval_source="fts")
- Rank 2: doc2, version 1, chunk 1 (retrieval_source="fts")

List 2 (vector):
- Rank 1: doc2, version 1, chunk 1 (retrieval_source="vector")
- Rank 2: doc3, version 2, chunk 0 (retrieval_source="vector")

Score Calculation (k = 60)

doc2:1:1 (appears in both lists):
- From fts at rank 2: $\frac{1}{60 + 2} = \frac{1}{62} \approx 0.016129$
- From vector at rank 1: $\frac{1}{60 + 1} = \frac{1}{61} \approx 0.016393$
- Total rrf_score: $\approx 0.032522$, retrieval_sources: ["fts", "vector"]

doc1:1:0 (only in fts at rank 1):
- Total rrf_score: $\frac{1}{60 + 1} \approx 0.016393$, retrieval_sources: ["fts"]

doc3:2:0 (only in vector at rank 2):
- Total rrf_score: $\frac{1}{60 + 2} \approx 0.016129$, retrieval_sources: ["vector"]

So we have 
doc2:v1:c1 | score=0.032522 | sources=['fts', 'vector']
doc1:v1:c0 | score=0.016393 | sources=['fts']
doc3:v2:c0 | score=0.016129 | sources=['vector']

doc2:v1:c1 rises to #1 because consensus across retrievers boosts its combined rank score above any single-list result.
"""