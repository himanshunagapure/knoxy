from app.core.config import settings
from app.core.qdrant import (
    check_qdrant_connection,
    close_qdrant_connection,
)
from app.repositories.vector.qdrant_repository import (
    ensure_qdrant_collection,
)


def initialize_qdrant() -> None:
    """
    Initialize Qdrant collection and payload indexes.
    """

    if not check_qdrant_connection():
        raise RuntimeError(
            "Cannot connect to Qdrant. "
            "Make sure the Qdrant server is running."
        )

    ensure_qdrant_collection()

    print("Qdrant initialized successfully!")
    print(f"Collection: {settings.qdrant_collection_name}")
    print(f"Vector size: {settings.qdrant_vector_size}")
    print("Distance: Cosine")
    print("Payload indexes: org_id, document_id, version")


if __name__ == "__main__":
    try:
        initialize_qdrant()
    finally:
        close_qdrant_connection()