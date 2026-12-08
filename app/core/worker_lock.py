import hashlib
import secrets
from uuid import UUID

from app.core.redis import redis_client


LOCK_TTL_SECONDS = 30 * 60

_RELEASE_LOCK_SCRIPT = """
if redis.call('get', KEYS[1]) == ARGV[1] then
    return redis.call('del', KEYS[1])
end
return 0
"""


def build_document_lock_key(
    org_id: UUID | str,
    document_id: UUID | str,
    version: int,
) -> str:
    raw = f"{org_id}:{document_id}:{version}".encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    return f"knoxy:ingestion-lock:{digest}"


def acquire_document_lock(
    org_id: UUID | str,
    document_id: UUID | str,
    version: int,
    ttl_seconds: int = LOCK_TTL_SECONDS,
) -> tuple[str, str] | None:
    """Acquire a Redis lease. Returns (key, owner_token), or None if busy."""
    key = build_document_lock_key(org_id, document_id, version)
    owner_token = secrets.token_urlsafe(32)
    acquired = redis_client.set(
        key,
        owner_token,
        nx=True,
        ex=ttl_seconds,
    )
    return (key, owner_token) if acquired else None


def release_document_lock(lock: tuple[str, str] | None) -> None:
    """Release only the lock owned by this worker."""
    if lock is None:
        return
    key, owner_token = lock
    redis_client.eval(_RELEASE_LOCK_SCRIPT, 1, key, owner_token)
