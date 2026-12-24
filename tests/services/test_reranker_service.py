from unittest.mock import MagicMock

import pytest

from app.core.config import settings
from app.services.ai import reranker_service


@pytest.fixture(autouse=True)
def reset_active_reranker():
    reranker_service.unload_reranker()
    yield
    reranker_service.unload_reranker()


def test_unknown_or_ambiguous_language_defaults_to_ettin(monkeypatch):
    monkeypatch.setattr(reranker_service, "detect_languages", lambda query, chunks: set())

    selected = reranker_service.select_reranker_model(
        "A short question",
        [{"text": "A short passage"}],
    )

    assert selected == settings.reranker_english_model_name


def test_english_selects_ettin(monkeypatch):
    monkeypatch.setattr(reranker_service, "detect_languages", lambda query, chunks: {"en"})

    selected = reranker_service.select_reranker_model(
        "What are the skills?",
        [{"text": "The document is written in English."}],
    )

    assert selected == settings.reranker_english_model_name


def test_english_query_over_hindi_content_selects_multilingual(monkeypatch):
    monkeypatch.setattr(
        reranker_service,
        "detect_languages",
        lambda query, chunks: {"en", "hi"},
    )

    selected = reranker_service.select_reranker_model(
        "What does this document say?",
        [{"text": "यह हिंदी में लिखा गया दस्तावेज़ है।"}],
    )

    assert selected == settings.reranker_multilingual_model_name


def test_marathi_selects_multilingual(monkeypatch):
    monkeypatch.setattr(
        reranker_service,
        "detect_languages",
        lambda query, chunks: {"mr"},
    )

    selected = reranker_service.select_reranker_model(
        "या दस्तऐवजात काय आहे?",
        [{"text": "हा मराठी मजकूर आहे."}],
    )

    assert selected == settings.reranker_multilingual_model_name


def test_unsupported_non_english_selects_bge_fallback(monkeypatch):
    monkeypatch.setattr(
        reranker_service,
        "detect_languages",
        lambda query, chunks: {"en", "ne"},
    )

    selected = reranker_service.select_reranker_model(
        "What does this document say?",
        [{"text": "An unsupported language passage."}],
    )

    assert selected == settings.reranker_fallback_model_name


def test_only_one_model_is_loaded_and_reused_until_language_switch(monkeypatch):
    created = []

    def fake_load(model_name):
        model = object()
        created.append((model_name, model))
        return model

    monkeypatch.setattr(reranker_service, "_load_model", fake_load)

    english_model = reranker_service.get_reranker(settings.reranker_english_model_name)
    assert reranker_service.get_reranker(settings.reranker_english_model_name) is english_model
    assert len(created) == 1
    assert reranker_service._active_model_name == settings.reranker_english_model_name

    multilingual_model = reranker_service.get_reranker(
        settings.reranker_multilingual_model_name
    )
    assert multilingual_model is not english_model
    assert len(created) == 2
    assert reranker_service._active_model is multilingual_model
    assert reranker_service._active_model_name == settings.reranker_multilingual_model_name


def test_english_reranking_uses_cross_encoder_predict(monkeypatch):
    fake_reranker = MagicMock()
    fake_reranker.predict.return_value = [0.2, 0.9]

    monkeypatch.setattr(
        reranker_service,
        "detect_languages",
        lambda query, chunks: {"en"},
    )
    monkeypatch.setattr(
        reranker_service,
        "get_reranker",
        lambda model_name: fake_reranker,
    )

    chunks = [
        {"document_id": "doc-1", "text": "First passage"},
        {"document_id": "doc-2", "text": "Second passage"},
    ]
    results = reranker_service.rerank_chunks("What are the skills?", chunks)

    assert results[0]["document_id"] == "doc-2"
    assert results[0]["reranker_score"] == 0.9
    assert results[1]["document_id"] == "doc-1"
    fake_reranker.predict.assert_called_once()
    fake_reranker.compute_score.assert_not_called()


def test_bge_fallback_uses_flag_embedding_score_api(monkeypatch):
    fake_reranker = MagicMock()
    fake_reranker.compute_score.return_value = [0.8]

    monkeypatch.setattr(
        reranker_service,
        "detect_languages",
        lambda query, chunks: {"ne"},
    )
    monkeypatch.setattr(
        reranker_service,
        "get_reranker",
        lambda model_name: fake_reranker,
    )

    results = reranker_service.rerank_chunks(
        "Unsupported language question",
        [{"text": "A passage", "document_id": "doc-1"}],
    )

    assert results[0]["reranker_score"] == 0.8
    fake_reranker.compute_score.assert_called_once()
    fake_reranker.predict.assert_not_called()


def test_rerank_empty_chunks():
    assert reranker_service.rerank_chunks("What are the skills?", []) == []


def test_rerank_rejects_empty_query():
    with pytest.raises(ValueError):
        reranker_service.rerank_chunks("", [])
