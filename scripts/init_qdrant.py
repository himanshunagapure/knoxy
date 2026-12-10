from qdrant_client.models import Distance, VectorParams

from app.core.config import settings
from app.core.qdrant import get_qdrant_client


def initialize_qdrant():
    client = get_qdrant_client()

    collection_name = settings.qdrant_collection_name

    # Check whether collection already exists
    if client.collection_exists(collection_name):
        print(f"Collection already exists: {collection_name}")
        return

    # Create collection
    # Why 1024?
    # Because our selected embedding model, BGE-M3, generates 1024-dimensional dense embeddings.
    client.create_collection(
        collection_name=collection_name,
        vectors_config=VectorParams(
            size=1024,
            distance=Distance.COSINE,
        ),
    )

    print(f"Collection created successfully: {collection_name}")


if __name__ == "__main__":
    initialize_qdrant()