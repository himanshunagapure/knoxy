# responsible only for creating and managing the connection.
from qdrant_client import QdrantClient

from app.core.config import settings

# We use one shared client rather than creating a new client every time we need to query vectors.
# Create Qdrant client
qdrant_client = QdrantClient(
    url=settings.qdrant_url,
    timeout=settings.qdrant_timeout_seconds,
)


def get_qdrant_client() -> QdrantClient:
    """
    Return the shared Qdrant client.
    """
    return qdrant_client


def check_qdrant_connection() -> bool:
    """
    Check whether Qdrant is reachable.
    """
    try:
        qdrant_client.get_collections()
        return True

    except Exception:
        return False


def close_qdrant_connection() -> None:
    """
    Close the Qdrant client connection.
    """
    qdrant_client.close()