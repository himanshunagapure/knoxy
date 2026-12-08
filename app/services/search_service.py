# This service:
# - Checks organization membership and documents:search permission.
# - Checks Redis for cached results.
# - Calls the repository if there is no cache entry.
# - Stores results in Redis for 60 seconds.
# - Does not fail the search if Redis is unavailable.

import hashlib
import json
import logging
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.redis import redis_client
from app.models.user import User

from app.repositories.document_search_repository import (
    search_documents,
)

from app.services.authorization_service import (
    authorize_organization_action,
)


logger = logging.getLogger(__name__)

SEARCH_CACHE_TTL_SECONDS = 60


def _get_cache_key(
    org_id: UUID,
    query: str,
    limit: int,
    offset: int,
) -> str:

    normalized_query = " ".join(query.casefold().split())

    cache_data = (
        f"{normalized_query}|{limit}|{offset}"
    )

    digest = hashlib.sha256(
        cache_data.encode("utf-8")
    ).hexdigest()

    return f"search:{org_id}:{digest}"


def invalidate_org_search_cache(org_id: UUID) -> None:
    """
    Remove cached search results for one organization.

    Called when a document's searchable content changes.
    """

    try:
        pattern = f"search:{org_id}:*"

        keys = list(
            redis_client.scan_iter(
                match=pattern,
                count=100,
            )
        )

        if keys:
            redis_client.delete(*keys)

    except Exception:
        logger.warning(
            "Could not invalidate search cache for org=%s",
            org_id,
            exc_info=True,
        )


def search_organization_documents(
    db: Session,
    org_id: UUID,
    current_user: User,
    query: str,
    limit: int = 20,
    offset: int = 0,
) -> dict:

    # 1. Authorization must happen before accessing the cache.
    authorize_organization_action(
        db=db,
        org_id=org_id,
        current_user=current_user,
        permission="documents:search",
    )

    normalized_query = " ".join(query.split())

    # 2. Generate the cache key.
    cache_key = _get_cache_key(
        org_id,
        normalized_query,
        limit,
        offset,
    )

    # 3. Check Redis.
    try:
        cached_result = redis_client.get(cache_key)

        if cached_result:
            return json.loads(cached_result)

    except Exception:
        logger.warning(
            "Search cache read failed. Using PostgreSQL.",
            exc_info=True,
        )

    # 4. Query PostgreSQL.
    items, total = search_documents(
        db=db,
        org_id=org_id,
        query_text=normalized_query,
        limit=limit,
        offset=offset,
    )

    response = {
        "query": normalized_query,
        "items": [
            {
                **item,
                "document_id": str(item["document_id"]),
                "created_at": item["created_at"].isoformat(),
            }
            for item in items
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_next": offset + len(items) < total,
    }

    # 5. Cache the response.
    try:
        redis_client.setex(
            cache_key,
            SEARCH_CACHE_TTL_SECONDS,
            json.dumps(response),
        )

    except Exception:
        logger.warning(
            "Search cache write failed.",
            exc_info=True,
        )

    return response