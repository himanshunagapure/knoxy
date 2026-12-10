from uuid import UUID

from app.core.qdrant import get_qdrant_client, close_qdrant_connection
from app.core.config import settings
from app.repositories.vector.qdrant_repository import (
    upsert_chunk_vectors,
    search_similar_chunks,
    count_document_vectors,
    delete_document_version_vectors,
)


ORG_ID = UUID("11111111-1111-4111-8111-111111111111")
DOCUMENT_ID = UUID("22222222-2222-4222-8222-222222222222")


def test_qdrant_repository_operations():
    client = get_qdrant_client()

    vector = [0.1] * settings.qdrant_vector_size

    try:
        # 1. Insert a sample chunk vector
        inserted = upsert_chunk_vectors(
            org_id=ORG_ID,
            document_id=DOCUMENT_ID,
            version=1,
            chunks=[
                {
                    "chunk_index": 0,
                    "vector": vector,
                    "mongo_chunk_id": "sample-mongo-chunk-001",
                }
            ],
        )

        print("Inserted vectors:", inserted)

        # 2. Count vectors
        count = count_document_vectors(
            org_id=ORG_ID,
            document_id=DOCUMENT_ID,
            version=1,
        )

        print("Vector count:", count)
        assert count == 1

        # 3. Search vectors for this organization
        results = search_similar_chunks(
            query_vector=vector,
            org_id=ORG_ID,
            limit=5,
        )

        print("\nSearch results:")

        for result in results:
            print("Point ID:", result.id)
            print("Score:", result.score)
            print("Payload:", result.payload)

        assert len(results) >= 1

        assert results[0].payload["org_id"] == str(ORG_ID)
        assert results[0].payload["document_id"] == str(DOCUMENT_ID)

        # 4. Delete this document version's vectors
        delete_document_version_vectors(
            org_id=ORG_ID,
            document_id=DOCUMENT_ID,
            version=1,
        )

        remaining = count_document_vectors(
            org_id=ORG_ID,
            document_id=DOCUMENT_ID,
            version=1,
        )

        print("\nRemaining vectors:", remaining)

        assert remaining == 0

        print("\nQdrant repository operations completed!")

    finally:
        close_qdrant_connection()


if __name__ == "__main__":
    test_qdrant_repository_operations()