# It will handle:
# - Saving chunks.
# - Retrieving chunks.
# - Counting chunks.
# - Deleting chunks.
# - Replacing the stored chunk set for a particular document version.


from datetime import datetime, timezone
from typing import Any
from uuid import UUID
from bson import ObjectId
from pymongo import ASCENDING, UpdateOne

from app.core.mongodb import get_mongo_collection


def _chunk_collection():
    """Return the chunks collection."""

    return get_mongo_collection("chunks")


def save_document_chunks(
    org_id: UUID,
    document_id: UUID,
    version: int,
    chunks: list[dict[str, Any]],
) -> int:
    """
    Save chunks for a document version.

    Uses bulk upserts so repeating the same operation does
    not create duplicate chunks.

    Existing chunks at indexes no longer present in the
    incoming list are removed.

    Returns the number of chunks submitted.
    """

    if version < 1:
        raise ValueError("Document version must be >= 1.")

    collection = _chunk_collection()

    organization_id = str(org_id)
    document_identifier = str(document_id)

    operations = []
    now = datetime.now(timezone.utc)

    for index, chunk in enumerate(chunks):

        chunk_text = chunk.get("text")

        if not isinstance(chunk_text, str) or not chunk_text.strip():
            raise ValueError(
                f"Chunk at index {index} must contain non-empty text."
            )

        token_count = chunk.get("token_count", 0)

        if not isinstance(token_count, int) or token_count < 0:
            raise ValueError(
                f"Invalid token_count for chunk {index}."
            )

        start_index = chunk.get("start_index")

        if start_index is not None:
            if not isinstance(start_index, int) or start_index < 0:
                raise ValueError(
                    f"Invalid start_index for chunk {index}."
                )

        identity = {
            "org_id": organization_id,
            "document_id": document_identifier,
            "version": version,
            "chunk_index": index,
        }

        chunk_document = {
            **identity,
            "text": chunk_text,
            "token_count": token_count,
            "start_index": start_index,
            "created_at": now,
        }

        operations.append(
            UpdateOne(
                identity,
                {
                    "$set": chunk_document,
                },
                upsert=True,
            )
        )

    # Save or update chunks in one bulk operation.
    if operations:
        collection.bulk_write(
            operations,
            ordered=True,
        )

    # Remove old chunks beyond the new chunk count.
    # This also removes all chunks when chunks is empty.
    collection.delete_many({
        "org_id": organization_id,
        "document_id": document_identifier,
        "version": version,
        "chunk_index": {"$gte": len(chunks)},
    })

    return len(chunks)


def get_document_chunks(
    org_id: UUID,
    document_id: UUID,
    version: int | None = None,
) -> list[dict[str, Any]]:
    """
    Retrieve chunks for one organization and document.

    Results are ordered by chunk_index.
    """

    query = {
        "org_id": str(org_id),
        "document_id": str(document_id),
    }

    if version is not None:
        query["version"] = version

    return list(
        _chunk_collection()
        .find(query)
        .sort("chunk_index", ASCENDING)
    )


def get_document_chunk(
    org_id: UUID,
    document_id: UUID,
    version: int,
    chunk_index: int,
) -> dict[str, Any] | None:
    """Retrieve one specific chunk."""

    return _chunk_collection().find_one({
        "org_id": str(org_id),
        "document_id": str(document_id),
        "version": version,
        "chunk_index": chunk_index,
    })


def count_document_chunks(
    org_id: UUID,
    document_id: UUID,
    version: int | None = None,
) -> int:
    """Count chunks belonging to one organization/document."""

    query = {
        "org_id": str(org_id),
        "document_id": str(document_id),
    }

    if version is not None:
        query["version"] = version

    return _chunk_collection().count_documents(query)


def delete_document_chunks(
    org_id: UUID,
    document_id: UUID,
    version: int | None = None,
) -> int:
    """
    Delete chunks for one organization/document.

    If version is provided, only that version is deleted.
    Otherwise, all versions for that document are deleted.
    """

    query = {
        "org_id": str(org_id),
        "document_id": str(document_id),
    }

    if version is not None:
        query["version"] = version

    result = _chunk_collection().delete_many(query)

    return result.deleted_count

# This adds a second tenant-isolation check. Even if Qdrant returns a point, MongoDB only returns chunk records belonging to the requested organization.
def get_chunks_by_mongo_ids(
    org_id: UUID,
    mongo_chunk_ids: list[str],
) -> list[dict[str, Any]]:
    """
    Retrieve multiple chunks by MongoDB IDs.

    Organization filtering is mandatory.
    """

    if not mongo_chunk_ids:
        return []

    object_ids = []

    for chunk_id in mongo_chunk_ids:
        if ObjectId.is_valid(chunk_id):
            object_ids.append(ObjectId(chunk_id))

    if not object_ids:
        return []

    return list(
        _chunk_collection().find({
            "org_id": str(org_id),
            "_id": {"$in": object_ids},
        })
    )