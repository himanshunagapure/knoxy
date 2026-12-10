import pytest

from app.services.ai import embedding_service


class FakeEmbeddingModel:

    def encode(self, texts, **kwargs):
        return {
            "dense_vecs": [
                [0.1] * 1024
                for _ in texts
            ]
        }


def test_embed_texts_returns_1024_dimension_vectors(monkeypatch):
    monkeypatch.setattr(
        embedding_service,
        "get_embedding_model",
        lambda: FakeEmbeddingModel(),
    )

    vectors = embedding_service.embed_texts([
        "Knoxy knowledge management",
        "Enterprise document search",
    ])

    assert len(vectors) == 2
    assert len(vectors[0]) == 1024
    assert len(vectors[1]) == 1024


def test_embed_query_returns_vector(monkeypatch):
    monkeypatch.setattr(
        embedding_service,
        "get_embedding_model",
        lambda: FakeEmbeddingModel(),
    )

    vector = embedding_service.embed_query(
        "What is Knoxy?"
    )

    assert len(vector) == 1024


def test_embed_texts_empty_list():
    assert embedding_service.embed_texts([]) == []


def test_embed_texts_rejects_empty_text():
    with pytest.raises(ValueError):
        embedding_service.embed_texts([""])


def test_embed_query_rejects_empty_query():
    with pytest.raises(ValueError):
        embedding_service.embed_query("   ")