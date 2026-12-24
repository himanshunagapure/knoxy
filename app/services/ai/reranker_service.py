"""Memory-conscious, language-aware reranking for Knoxy's hybrid RAG pipeline.

Only one reranker model is kept in memory per application process. English is
handled by Ettin; supported non-English content uses the Horizon multilingual
model; unsupported non-English content uses the existing BGE reranker as a
last-resort fallback. Models are loaded lazily when first selected.
"""

import gc
import logging
import sys
from math import isfinite
from threading import RLock
from typing import Any

from app.core.config import settings

logger = logging.getLogger(__name__)


class RerankerError(RuntimeError):
    """Raised when a reranker cannot be loaded or inference fails."""


# A single active model prevents Ettin, Horizon, and BGE from accumulating in
# RAM. The lock also prevents one request from swapping models while another
# request is running inference with the current model.
_MODEL_LOCK = RLock()
_active_model_name: str | None = None
_active_model: Any | None = None


def detect_languages(query: str, chunks: list[dict[str, Any]]) -> set[str]:
    """Detect confident languages in the query and retrieved passages.

    Looking at passages as well as the query is important for cross-language
    retrieval, e.g. an English question retrieving Hindi or Marathi documents.
    Short or ambiguous samples are ignored. An empty result intentionally
    routes to Ettin because Ettin is Knoxy's default/first-choice reranker.
    """
    try:
        from langdetect import DetectorFactory, detect_langs
    except ImportError as exc:
        raise RerankerError(
            "Language detection dependency is missing. Install requirements.txt."
        ) from exc

    # langdetect is non-deterministic on ambiguous input unless seeded.
    DetectorFactory.seed = 0

    samples = [query]
    samples.extend(str(chunk.get("text", ""))[:1500] for chunk in chunks)

    detected_languages: set[str] = set()
    for sample in samples:
        text = " ".join(sample.split())
        if len(text) < settings.reranker_language_min_chars:
            continue

        try:
            candidates = detect_langs(text)
        except Exception:
            logger.debug("Language detection failed for one reranker sample.")
            continue

        if not candidates:
            continue

        best = candidates[0]
        if float(best.prob) < settings.reranker_language_min_probability:
            continue

        language_code = str(best.lang).lower()
        if language_code in {"zh-cn", "zh-tw"}:
            language_code = "zh"
        detected_languages.add(language_code)

    return detected_languages


def select_reranker_model(
    query: str,
    chunks: list[dict[str, Any]],
) -> str:
    """Select Ettin first, Horizon for supported non-English, otherwise BGE.

    - English or unidentified/ambiguous language: Ettin.
    - Any confidently detected non-English language that is in Horizon's
      configured allowlist: Horizon. This also handles English queries over
      non-English passages.
    - Any confidently detected non-English language outside that allowlist:
      the existing BGE reranker as a last-resort fallback.
    """
    languages = detect_languages(query, chunks)
    non_english_languages = languages - {"en"}

    if not non_english_languages:
        selected_model = settings.reranker_english_model_name
    elif non_english_languages.issubset(
        settings.reranker_multilingual_languages
    ):
        selected_model = settings.reranker_multilingual_model_name
    else:
        selected_model = settings.reranker_fallback_model_name

    logger.info(
        "Selected reranker %s for detected languages=%s",
        selected_model,
        sorted(languages) if languages else ["unknown; defaulting to English Ettin"],
    )
    return selected_model


def _release_active_model() -> None:
    """Drop the active model and release Python/CUDA memory where possible."""
    global _active_model_name, _active_model

    previous_model = _active_model
    previous_name = _active_model_name
    _active_model = None
    _active_model_name = None

    if previous_model is not None:
        logger.info("Unloading reranker %s before loading another model.", previous_name)
        del previous_model
        gc.collect()

        # torch is imported by either model backend. Avoid importing it just
        # for cleanup if no model has been loaded in this process.
        torch_module = sys.modules.get("torch")
        if (
            torch_module is not None
            and settings.reranker_device.startswith("cuda")
            and torch_module.cuda.is_available()
        ):
            torch_module.cuda.empty_cache()


def unload_reranker() -> None:
    """Explicitly unload the active reranker (useful for shutdown/tests)."""
    with _MODEL_LOCK:
        _release_active_model()


def _load_model(model_name: str) -> Any:
    """Instantiate exactly the selected model; no other model is imported."""
    device = settings.reranker_device
    logger.info("Loading reranker %s on %s", model_name, device)

    if model_name == settings.reranker_fallback_model_name:
        # Reuse the existing FlagEmbedding implementation only for the
        # unsupported-language fallback. It is not loaded for normal English
        # or supported multilingual requests.
        from FlagEmbedding import FlagReranker

        model = FlagReranker(
            model_name,
            use_fp16=device.startswith("cuda"),
            devices=[device],
        )
    else:
        # Ettin and Horizon are loaded only when their language route is used.
        from sentence_transformers import CrossEncoder
        from torch import nn

        if model_name == settings.reranker_english_model_name:
            max_length = settings.reranker_english_max_length
        elif model_name == settings.reranker_multilingual_model_name:
            max_length = settings.reranker_multilingual_max_length
        else:
            raise RerankerError(f"Unknown reranker model configured: {model_name}")

        model = CrossEncoder(
            model_name,
            device=device,
            max_length=max_length,
            activation_fn=nn.Identity(),
        )

    logger.info("Reranker %s loaded successfully.", model_name)
    return model


def get_reranker(model_name: str | None = None) -> Any:
    """Return the requested model, keeping only one model resident in memory.

    The default is Ettin. A model is downloaded/loaded only after the router
    selects it. Switching languages unloads the currently active model first.
    """
    global _active_model_name, _active_model

    selected_model = model_name or settings.reranker_english_model_name

    with _MODEL_LOCK:
        if _active_model is not None and _active_model_name == selected_model:
            return _active_model

        if _active_model is not None:
            _release_active_model()

        try:
            loaded_model = _load_model(selected_model)
        except Exception as exc:
            logger.exception("Could not load reranker %s.", selected_model)
            raise RerankerError(
                f"Could not load reranker model: {selected_model}."
            ) from exc

        _active_model = loaded_model
        _active_model_name = selected_model
        return _active_model


def _compute_scores(
    reranker: Any,
    model_name: str,
    pairs: list[list[str]],
) -> list[float]:
    """Run the backend-specific API and return raw relevance scores."""
    if model_name == settings.reranker_fallback_model_name:
        scores = reranker.compute_score(
            pairs,
            batch_size=settings.reranker_batch_size,
            max_length=settings.reranker_fallback_max_length,
            normalize=False,
        )
    else:
        scores = reranker.predict(
            pairs,
            batch_size=settings.reranker_batch_size,
            show_progress_bar=False,
        )

    if hasattr(scores, "reshape"):
        scores = scores.reshape(-1)
    if hasattr(scores, "tolist"):
        scores = scores.tolist()
    if isinstance(scores, (int, float)):
        scores = [scores]

    normalized_scores = [float(score) for score in scores]
    if not all(isfinite(score) for score in normalized_scores):
        raise RerankerError("Reranker returned a non-finite relevance score.")
    return normalized_scores


def rerank_chunks(
    query: str,
    chunks: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Rerank candidate chunks with the one model selected for their language."""
    if not query or not query.strip():
        raise ValueError("Query must not be empty.")
    if not chunks:
        return []

    try:
        model_name = select_reranker_model(query, chunks)
        pairs = [[query, str(chunk["text"])] for chunk in chunks]

        # Hold the lock for model retrieval AND inference. This prevents an
        # overlapping request from replacing the active model mid-inference.
        with _MODEL_LOCK:
            reranker = get_reranker(model_name)
            scores = _compute_scores(reranker, model_name, pairs)

        if len(scores) != len(chunks):
            raise RerankerError(
                "Reranker score count does not match chunk count."
            )

        results = [
            {**chunk, "reranker_score": score}
            for chunk, score in zip(chunks, scores)
        ]
        results.sort(key=lambda item: item["reranker_score"], reverse=True)
        return results

    except RerankerError:
        raise
    except Exception as exc:
        logger.exception("Reranking failed.")
        raise RerankerError("Could not rerank retrieved chunks.") from exc
