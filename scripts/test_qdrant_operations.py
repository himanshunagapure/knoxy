from qdrant_client.models import PointStruct

from app.core.config import settings
from app.core.qdrant import get_qdrant_client


def test_vector_operations():
    client = get_qdrant_client()

    collection_name = settings.qdrant_collection_name

    # Create a sample 1024-dimensional vector
    sample_vector = [0.1] * 1024

    # Insert vector
    client.upsert(
        collection_name=collection_name,
        points=[
            PointStruct(
                id=1,
                vector=sample_vector,
                payload={
                    "org_id": "test-org-001",
                    "document_id": "test-document-001",
                    "version": 1,
                    "chunk_index": 0,
                    "text": "This is a sample Knoxy document chunk.",
                },
            )
        ],
        wait=True,
    )

    print("Sample vector inserted successfully!")

    # Retrieve vector using the same vector
    results = client.query_points(
        collection_name=collection_name,
        query=sample_vector,
        limit=1,
        with_payload=True,
    ).points

    print("\nSearch results:")

    for result in results:
        print("ID:", result.id)
        print("Score:", result.score)
        print("Payload:", result.payload)


if __name__ == "__main__":
    test_vector_operations()