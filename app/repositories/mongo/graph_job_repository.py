"""Tracking record for graph building, one per document version."""
from datetime import datetime, timezone
from uuid import UUID

from app.core.mongodb import get_mongo_collection


def _collection():
    return get_mongo_collection("graph_jobs")


def identity(org_id, document_id, version: int) -> dict:
    return {
        "org_id": str(org_id),
        "document_id": str(document_id),
        "version": version,
    }


def set_state(org_id, document_id, version: int, **fields) -> None:
    _collection().update_one(
        identity(org_id, document_id, version),
        {"$set": {**fields, "updated_at": datetime.now(timezone.utc)}},
        upsert=True,
    )


def get_state(org_id, document_id, version: int) -> dict | None:
    return _collection().find_one(identity(org_id, document_id, version))


def delete_for_document(org_id: UUID, document_id: UUID) -> None:
    _collection().delete_many({
        "org_id": str(org_id),
        "document_id": str(document_id),
    })
