from unittest.mock import MagicMock

from app.core import qdrant


def test_get_qdrant_client():
    client = qdrant.get_qdrant_client()

    assert client is qdrant.qdrant_client


def test_check_qdrant_connection_success(monkeypatch):
    mock_client = MagicMock()

    mock_client.get_collections.return_value = []

    monkeypatch.setattr(
        qdrant,
        "qdrant_client",
        mock_client,
    )

    result = qdrant.check_qdrant_connection()

    assert result is True

    mock_client.get_collections.assert_called_once()


def test_check_qdrant_connection_failure(monkeypatch):
    mock_client = MagicMock()

    mock_client.get_collections.side_effect = Exception(
        "Qdrant is unavailable"
    )

    monkeypatch.setattr(
        qdrant,
        "qdrant_client",
        mock_client,
    )

    result = qdrant.check_qdrant_connection()

    assert result is False