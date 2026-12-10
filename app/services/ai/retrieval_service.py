# This service connects the embedding model, Qdrant and MongoDB.
from uuid import UUID
from typing import Any

from app.services.ai.embedding_service import embed_query

from app.repositories.vector.qdrant_repository import (
    search_similar_chunks,
)

from app.repositories.mongo.chunk_repository import (
    get_chunks_by_mongo_ids,
)


def retrieve_semantic_chunks(
    query: str,
    org_id: UUID,
    limit: int = 10,
    document_id: UUID | None = None,
    version: int | None = None,
) -> list[dict[str, Any]]:
    """
    Perform semantic retrieval.

    Flow:
        Question
          -> BGE-M3 query embedding
          -> Qdrant vector search
          -> MongoDB chunk lookup
          -> Return original chunk text

    Organization filtering is mandatory.
    """

    if not query or not query.strip():
        raise ValueError("Query must not be empty.")

    if limit < 1 or limit > 100:
        raise ValueError("limit must be between 1 and 100.")

    # 1. Convert the question into a vector.
    query_vector = embed_query(query)

    # 2. Search Qdrant.
    points = search_similar_chunks(
        query_vector=query_vector,
        org_id=org_id,
        limit=limit,
        document_id=document_id,
        version=version,
    )

    if not points:
        return []

    # 3. Extract MongoDB chunk references.
    valid_points = []

    mongo_ids = []

    for point in points:
        payload = point.payload or {}

        # Defense-in-depth organization check.
        if payload.get("org_id") != str(org_id):
            continue

        mongo_chunk_id = payload.get("mongo_chunk_id")

        if not mongo_chunk_id:
            continue

        valid_points.append(point)
        mongo_ids.append(mongo_chunk_id)

    if not mongo_ids:
        return []

    # 4. Fetch original text from MongoDB.
    mongo_chunks = get_chunks_by_mongo_ids(
        org_id=org_id,
        mongo_chunk_ids=mongo_ids,
    )

    chunks_by_id = {
        str(chunk["_id"]): chunk
        for chunk in mongo_chunks
    }

    # 5. Reconstruct results in Qdrant ranking order.
    results = []

    for point in valid_points:
        payload = point.payload or {}

        mongo_chunk_id = payload["mongo_chunk_id"]

        mongo_chunk = chunks_by_id.get(mongo_chunk_id)

        if mongo_chunk is None:
            continue

        # Verify that the fetched MongoDB chunk matches
        # the Qdrant metadata.
        if mongo_chunk.get("document_id") != payload.get("document_id"):
            continue

        if mongo_chunk.get("version") != payload.get("version"):
            continue

        if mongo_chunk.get("chunk_index") != payload.get("chunk_index"):
            continue

        results.append({
            "org_id": payload["org_id"],
            "document_id": payload["document_id"],
            "version": payload["version"],
            "chunk_index": payload["chunk_index"],
            "mongo_chunk_id": mongo_chunk_id,
            "score": float(point.score),
            "text": mongo_chunk["text"],
            "token_count": mongo_chunk.get("token_count", 0),
            "start_index": mongo_chunk.get("start_index"),
        })

    return results
