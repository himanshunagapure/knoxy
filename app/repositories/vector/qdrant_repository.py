
from math import isfinite
from uuid import UUID, NAMESPACE_URL, uuid5
from typing import Any

from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct,
    Filter,
    FieldCondition,
    MatchValue,
    PayloadSchemaType,
)

from app.core.config import settings
from app.core.qdrant import get_qdrant_client


# ---------------------------------------------------------
# Collection initialization
# ---------------------------------------------------------

def ensure_qdrant_collection() -> None:
    """
    Create the Knoxy vector collection if it does not exist.

    Also create payload indexes required for tenant-scoped
    and document-scoped filtering.
    """

    client = get_qdrant_client()
    collection_name = settings.qdrant_collection_name

    if not client.collection_exists(collection_name):
        client.create_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(
                size=settings.qdrant_vector_size,
                distance=Distance.COSINE,
            ),
        )

    # These indexes support the filters used by Knoxy.
    payload_indexes = {
        "org_id": PayloadSchemaType.KEYWORD,
        "document_id": PayloadSchemaType.KEYWORD,
        "version": PayloadSchemaType.INTEGER,
    }

    for field_name, field_schema in payload_indexes.items():
        client.create_payload_index(
            collection_name=collection_name,
            field_name=field_name,
            field_schema=field_schema,
            wait=True,
        )


# ---------------------------------------------------------
# Deterministic point ID
# ---------------------------------------------------------

def generate_vector_point_id(
    org_id: UUID,
    document_id: UUID,
    version: int,
    chunk_index: int,
) -> str:
    """
    Generate a deterministic UUID for each document chunk.

    The same organization/document/version/chunk combination
    always produces the same Qdrant point ID.

    This makes retries and repeated upserts idempotent.
    """

    identity = (
        f"knoxy:{org_id}:{document_id}:{version}:{chunk_index}"
    )

    return str(uuid5(NAMESPACE_URL, identity))


# ---------------------------------------------------------
# Vector validation
# ---------------------------------------------------------

def _validate_vector(vector: list[float]) -> None:
    """
    Validate vector dimensions and numeric values.
    """

    if not isinstance(vector, list):
        raise ValueError("Vector must be a list.")

    if len(vector) != settings.qdrant_vector_size:
        raise ValueError(
            f"Expected {settings.qdrant_vector_size} dimensions, "
            f"received {len(vector)}."
        )

    if not all(
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and isfinite(value)
        for value in vector
    ):
        raise ValueError(
            "Vector must contain only finite numeric values."
        )


# ---------------------------------------------------------
# Insert / update vectors
# ---------------------------------------------------------

def upsert_chunk_vectors(
    org_id: UUID,
    document_id: UUID,
    version: int,
    chunks: list[dict[str, Any]],
) -> int:
    """
    Insert or update vector representations of document chunks.

    Each chunk must contain:
        chunk_index
        vector
        mongo_chunk_id

    Original chunk text remains in MongoDB.
    """

    if version < 1:
        raise ValueError("Document version must be >= 1.")

    client = get_qdrant_client()
    collection_name = settings.qdrant_collection_name

    points = []

    for chunk in chunks:

        chunk_index = chunk.get("chunk_index")

        if not isinstance(chunk_index, int) or chunk_index < 0:
            raise ValueError("Invalid chunk_index.")

        vector = chunk.get("vector")
        _validate_vector(vector)

        mongo_chunk_id = chunk.get("mongo_chunk_id")

        if not isinstance(mongo_chunk_id, str) or not mongo_chunk_id:
            raise ValueError("mongo_chunk_id is required.")

        point_id = generate_vector_point_id(
            org_id=org_id,
            document_id=document_id,
            version=version,
            chunk_index=chunk_index,
        )

        points.append(
            PointStruct(
                id=point_id,
                vector=vector,
                payload={
                    "org_id": str(org_id),
                    "document_id": str(document_id),
                    "version": version,
                    "chunk_index": chunk_index,
                    "mongo_chunk_id": mongo_chunk_id,
                },
            )
        )

    if points:
        client.upsert(
            collection_name=collection_name,
            points=points,
            wait=True,
        )

    return len(points)


# ---------------------------------------------------------
# Search vectors
# ---------------------------------------------------------

def search_similar_chunks(
    query_vector: list[float],
    org_id: UUID,
    limit: int = 10,
    document_id: UUID | None = None,
    version: int | None = None,
) -> list:
    """
    Search for semantically similar chunks.

    Organization filtering is mandatory.

    Optional filters:
        document_id
        version
    """

    if limit < 1 or limit > 100:
        raise ValueError("limit must be between 1 and 100.")

    if version is not None and version < 1:
        raise ValueError("version must be >= 1.")

    _validate_vector(query_vector)

    must_conditions = [
        FieldCondition(
            key="org_id",
            match=MatchValue(value=str(org_id)),
        )
    ]

    if document_id is not None:
        must_conditions.append(
            FieldCondition(
                key="document_id",
                match=MatchValue(value=str(document_id)),
            )
        )

    if version is not None:
        must_conditions.append(
            FieldCondition(
                key="version",
                match=MatchValue(value=version),
            )
        )

    query_filter = Filter(
        must=must_conditions,
    )

    client = get_qdrant_client()

    response = client.query_points(
        collection_name=settings.qdrant_collection_name,
        query=query_vector,
        query_filter=query_filter,
        limit=limit,
        with_payload=True,
        with_vectors=False,
    )

    return response.points


# ---------------------------------------------------------
# Delete vectors for a document version
# ---------------------------------------------------------

def delete_document_version_vectors(
    org_id: UUID,
    document_id: UUID,
    version: int,
) -> None:
    """
    Delete vectors belonging to one document version.
    """

    if version < 1:
        raise ValueError("Document version must be >= 1.")

    client = get_qdrant_client()

    client.delete(
        collection_name=settings.qdrant_collection_name,
        points_selector=Filter(
            must=[
                FieldCondition(
                    key="org_id",
                    match=MatchValue(value=str(org_id)),
                ),
                FieldCondition(
                    key="document_id",
                    match=MatchValue(value=str(document_id)),
                ),
                FieldCondition(
                    key="version",
                    match=MatchValue(value=version),
                ),
            ]
        ),
        wait=True,
    )


# ---------------------------------------------------------
# Delete all vectors belonging to a document
# ---------------------------------------------------------

def delete_document_vectors(
    org_id: UUID,
    document_id: UUID,
) -> None:
    """
    Delete every vector belonging to one document
    in the specified organization.
    """

    client = get_qdrant_client()

    client.delete(
        collection_name=settings.qdrant_collection_name,
        points_selector=Filter(
            must=[
                FieldCondition(
                    key="org_id",
                    match=MatchValue(value=str(org_id)),
                ),
                FieldCondition(
                    key="document_id",
                    match=MatchValue(value=str(document_id)),
                ),
            ]
        ),
        wait=True,
    )


# ---------------------------------------------------------
# Count vectors
# ---------------------------------------------------------

def count_document_vectors(
    org_id: UUID,
    document_id: UUID,
    version: int | None = None,
) -> int:
    """
    Count vectors for a document, optionally for one version.
    """

    must_conditions = [
        FieldCondition(
            key="org_id",
            match=MatchValue(value=str(org_id)),
        ),
        FieldCondition(
            key="document_id",
            match=MatchValue(value=str(document_id)),
        ),
    ]

    if version is not None:
        must_conditions.append(
            FieldCondition(
                key="version",
                match=MatchValue(value=version),
            )
        )

    client = get_qdrant_client()

    result = client.count(
        collection_name=settings.qdrant_collection_name,
        count_filter=Filter(must=must_conditions),
        exact=True,
    )

    return result.count
