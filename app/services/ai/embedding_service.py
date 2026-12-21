
import logging
from functools import lru_cache
from math import isfinite
from typing import Any
from unittest.mock import patch

from app.core.config import settings

logger = logging.getLogger(__name__)


class EmbeddingError(RuntimeError):
    """Raised when embedding generation fails."""


@lru_cache(maxsize=1)
def get_embedding_model():
    """
    Load BGE-M3 once and reuse it.

    Configure the CPU backend before loading the model.
    Force eager attention for stable CPU inference.
    """
    try:
        import torch
        from transformers import AutoModel
        from FlagEmbedding import BGEM3FlagModel

        device = settings.embedding_device

        if device.startswith("cuda") and not torch.cuda.is_available():
            raise EmbeddingError(
                "CUDA was requested but no CUDA-compatible GPU is available."
            )

        if device == "cpu":
            # Configure CPU BEFORE loading BGE-M3.
            torch.set_num_threads(1)

            try:
                torch.set_num_interop_threads(1)
            except RuntimeError:
                # Inter-op threads may already have been initialized.
                logger.debug("PyTorch inter-op threads already initialized.")

            # Disable MKL-DNN CPU backend.
            torch.backends.mkldnn.enabled = False

            logger.info(
                "PyTorch CPU configuration: threads=%s, MKLDNN=%s",
                torch.get_num_threads(),
                torch.backends.mkldnn.enabled,
            )

        logger.info(
            "Loading embedding model %s on %s",
            settings.embedding_model_name,
            device,
        )

        if device == "cpu":
            # FlagEmbedding's internal loader does not expose
            # attn_implementation directly. Force eager attention.
            original_from_pretrained = AutoModel.from_pretrained

            def load_with_eager_attention(*args, **kwargs):
                kwargs["attn_implementation"] = "eager"
                return original_from_pretrained(*args, **kwargs)

            with patch.object(
                AutoModel,
                "from_pretrained",
                side_effect=load_with_eager_attention,
            ):
                model = BGEM3FlagModel(
                    settings.embedding_model_name,
                    use_fp16=False,
                    devices=device,
                    batch_size=settings.embedding_batch_size,
                    return_dense=True,
                    return_sparse=False,
                    return_colbert_vecs=False,
                )
        else:
            model = BGEM3FlagModel(
                settings.embedding_model_name,
                use_fp16=True,
                devices=device,
                batch_size=settings.embedding_batch_size,
                return_dense=True,
                return_sparse=False,
                return_colbert_vecs=False,
            )

        logger.info("Embedding model loaded successfully.")

        return model

    except EmbeddingError:
        raise

    except Exception as exc:
        logger.exception("Could not load BGE-M3.")
        raise EmbeddingError("Could not load embedding model.") from exc


def embed_texts(texts: list[str]) -> list[list[float]]:
    """
    Generate normalized dense embeddings for multiple texts.

    Returns one 1024-dimensional vector per input text.
    """
    if not isinstance(texts, list):
        raise ValueError("texts must be a list.")

    if not texts:
        return []

    for index, text in enumerate(texts):
        if not isinstance(text, str) or not text.strip():
            raise ValueError(
                f"Text at index {index} must be non-empty."
            )

    try:
        model = get_embedding_model()

        logger.info(
            "Starting BGE-M3 encode. Text count: %s",
            len(texts),
        )

        output: dict[str, Any] = model.encode(
            texts,
            batch_size=settings.embedding_batch_size,
            max_length=settings.embedding_max_length,
            return_dense=True,
            return_sparse=False,
            return_colbert_vecs=False,
        )

        logger.info("BGE-M3 encode completed successfully.")

        dense_vectors = output["dense_vecs"]

        if hasattr(dense_vectors, "tolist"):
            dense_vectors = dense_vectors.tolist()

        vectors = [
            [float(value) for value in vector]
            for vector in dense_vectors
        ]

        if len(vectors) != len(texts):
            raise EmbeddingError(
                "Embedding count does not match input text count."
            )

        for index, vector in enumerate(vectors):
            if len(vector) != settings.embedding_vector_size:
                raise EmbeddingError(
                    f"Invalid vector dimensions at index {index}. "
                    f"Expected {settings.embedding_vector_size}, "
                    f"received {len(vector)}."
                )

            if not all(isfinite(value) for value in vector):
                raise EmbeddingError(
                    f"Invalid numeric value in vector {index}."
                )

        return vectors

    except EmbeddingError:
        raise

    except Exception as exc:
        logger.exception("Embedding generation failed.")
        raise EmbeddingError(
            "Could not generate embeddings."
        ) from exc


def embed_query(query: str) -> list[float]:
    """Generate a dense embedding for a user's search question."""

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Query must not be empty.")

    vectors = embed_texts([query.strip()])

    return vectors[0]
