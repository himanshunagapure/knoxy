from datetime import datetime, timezone
from typing import Any

from app.core.mongodb import get_mongo_collection


def save_dead_letter(
    event_id: str,
    org_id: str,
    document_id: str,
    version: int,
    error: str,
    payload: dict[str, Any],
) -> None:
    """Upsert a terminally failed ingestion event for later inspection."""
    now = datetime.now(timezone.utc)
    query = {"event_id": str(event_id)}
    safe_payload = {
        key: value
        for key, value in payload.items()
        if key not in {"_id"}
    }

    get_mongo_collection("dead_letters").update_one(
        query,
        {
            "$set": {
                "event_id": str(event_id),
                "org_id": str(org_id),
                "document_id": str(document_id),
                "version": int(version),
                "status": "dead_letter",
                "error": str(error)[:4000],
                "payload": safe_payload,
                "failed_at": now,
                "updated_at": now,
            },
            "$setOnInsert": {"created_at": now},
        },
        upsert=True,
    )


def get_dead_letter(event_id: str) -> dict | None:
    return get_mongo_collection("dead_letters").find_one(
        {"event_id": str(event_id)}
    )
