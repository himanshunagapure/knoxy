# Reciprocal Rank Fusion combines rankings from different retrieval systems. It does not compare their raw similarity scores directly./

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