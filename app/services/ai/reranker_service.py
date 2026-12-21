# BGE Reranker v2 M3 takes a question and passage together and produces a relevance score. Higher scores mean stronger relevance.
import logging
from functools import lru_cache
from typing import Any

from app.core.config import settings

logger = logging.getLogger(__name__)


class RerankerError(RuntimeError):
    pass


@lru_cache(maxsize=1)
def get_reranker():
    """
    Load BGE Reranker v2 M3 once and reuse it.
    """

    try:
        from FlagEmbedding import FlagReranker

        device = settings.reranker_device

        logger.info(
            "Loading reranker %s on %s",
            settings.reranker_model_name,
            device,
        )

        reranker = FlagReranker(
            settings.reranker_model_name,
            use_fp16=device.startswith("cuda"),
            devices=[device],
        )

        logger.info("Reranker loaded successfully.")

        return reranker

    except Exception as exc:
        logger.exception("Could not load reranker.")
        raise RerankerError("Could not load reranker model.") from exc


def rerank_chunks(
    query: str,
    chunks: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Rerank candidate chunks using query-passage relevance.

    Returns chunks ordered by reranker score.
    """

    if not query or not query.strip():
        raise ValueError("Query must not be empty.")

    if not chunks:
        return []

    try:
        reranker = get_reranker()

        pairs = [
            [query, chunk["text"]]
            for chunk in chunks
        ]

        scores = reranker.compute_score(
            pairs,
            batch_size=4,
            max_length=512,
            normalize=False,
        )

        if isinstance(scores, (int, float)):
            scores = [scores]

        if len(scores) != len(chunks):
            raise RerankerError(
                "Reranker score count does not match chunk count."
            )

        results = []

        for chunk, score in zip(chunks, scores):
            results.append({
                **chunk,
                "reranker_score": float(score),
            })

        results.sort(
            key=lambda item: item["reranker_score"],
            reverse=True,
        )

        return results

    except RerankerError:
        raise

    except Exception as exc:
        logger.exception("Reranking failed.")
        raise RerankerError("Could not rerank retrieved chunks.") from exc