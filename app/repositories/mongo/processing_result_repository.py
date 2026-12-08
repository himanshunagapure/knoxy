# This repository stores processing metadata separately from the actual text chunks.

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.core.mongodb import get_mongo_collection


def _processing_collection():
    """Return the processing_results collection."""

    return get_mongo_collection("processing_results")


def save_processing_result(
    org_id: UUID,
    document_id: UUID,
    result: dict[str, Any],
) -> None:
    """
    Insert or update processing metadata.

    The organization and document identifiers are always
    controlled by this repository, not by the caller's result.
    """

    query = {
        "org_id": str(org_id),
        "document_id": str(document_id),
    }

    result_data = {
        key: value
        for key, value in result.items()
        if key not in {"_id", "org_id", "document_id"}
    }

    result_data["updated_at"] = datetime.now(timezone.utc)

    _processing_collection().update_one(
        query,
        {
            "$set": {
                **query,
                **result_data,
            },
            "$setOnInsert": {
                "created_at": datetime.now(timezone.utc),
            },
        },
        upsert=True,
    )


def get_processing_result(
    org_id: UUID,
    document_id: UUID,
) -> dict[str, Any] | None:
    """Retrieve processing metadata for one document."""

    return _processing_collection().find_one({
        "org_id": str(org_id),
        "document_id": str(document_id),
    })


def delete_processing_result(
    org_id: UUID,
    document_id: UUID,
) -> int:
    """Delete processing metadata for one document."""

    result = _processing_collection().delete_one({
        "org_id": str(org_id),
        "document_id": str(document_id),
    })

    return result.deleted_count
