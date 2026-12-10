from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.core.mongodb import get_mongo_collection


VALID_STATUSES = {
    "pending",
    "processing",
    "completed",
    "failed",
}


def _collection():
    return get_mongo_collection("embedding_jobs")


def update_embedding_job(
    org_id: UUID,
    document_id: UUID,
    version: int,
    status: str,
    details: dict[str, Any] | None = None,
) -> None:
    """
    Create or update embedding status for one document version.
    """

    if version < 1:
        raise ValueError("Version must be >= 1.")

    if status not in VALID_STATUSES:
        raise ValueError(f"Invalid embedding status: {status}")

    identity = {
        "org_id": str(org_id),
        "document_id": str(document_id),
        "version": version,
    }

    update_data = {
        "status": status,
        "updated_at": datetime.now(timezone.utc),
    }

    if details:
        update_data.update(details)

    _collection().update_one(
        identity,
        {
            "$set": update_data,
            "$setOnInsert": {
                **identity,
                "created_at": datetime.now(timezone.utc),
            },
        },
        upsert=True,
    )


def get_embedding_job(
    org_id: UUID,
    document_id: UUID,
    version: int,
) -> dict | None:
    """
    Retrieve embedding status for one document version.
    """

    return _collection().find_one({
        "org_id": str(org_id),
        "document_id": str(document_id),
        "version": version,
    })

def delete_embedding_job(
    org_id: UUID,
    document_id: UUID,
    version: int,
) -> int:
    """Delete one embedding-job tracking record."""

    result = _collection().delete_one({
        "org_id": str(org_id),
        "document_id": str(document_id),
        "version": version,
    })

    return result.deleted_count