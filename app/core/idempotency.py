import hashlib
import json
import secrets

from redis.exceptions import RedisError

from app.core.redis import redis_client


IDEMPOTENCY_TTL = 60 * 60 * 24  # 24 hours


class IdempotencyInProgress(Exception):
    pass


class IdempotencyCacheError(Exception):
    pass


def get_idempotency_redis_key(
    org_id: str,
    idempotency_key: str,
) -> str:
    key_hash = hashlib.sha256(
        idempotency_key.encode("utf-8")
    ).hexdigest()

    return f"knoxy:idempotency:{org_id}:{key_hash}"


def reserve_idempotency_key(
    redis_key: str,
) -> tuple[str | None, dict | None]:
    """
    Reserve a key for a new upload.

    Returns:
        (owner_token, None) for a new request.
        (None, response) if the request was already completed.

    Raises:
        IdempotencyInProgress if another request owns the key.
    """

    try:
        cached = redis_client.get(redis_key)

        if cached:
            data = json.loads(cached)

            if data.get("state") == "completed":
                return None, data["response"]

            raise IdempotencyInProgress(
                "An upload with this Idempotency-Key is already processing."
            )

        owner_token = secrets.token_urlsafe(32)

        reservation = json.dumps({
            "state": "processing",
            "owner": owner_token,
        })

        acquired = redis_client.set(
            redis_key,
            reservation,
            nx=True,
            ex=IDEMPOTENCY_TTL,
        )

        if acquired:
            return owner_token, None

        # Another request acquired the key between GET and SET.
        cached = redis_client.get(redis_key)

        if cached:
            data = json.loads(cached)

            if data.get("state") == "completed":
                return None, data["response"]

        raise IdempotencyInProgress(
            "An upload with this Idempotency-Key is already processing."
        )

    except IdempotencyInProgress:
        raise

    except (RedisError, ValueError, KeyError) as exc:
        raise IdempotencyCacheError(
            "Unable to access the idempotency cache."
        ) from exc


def complete_idempotency_key(
    redis_key: str,
    owner_token: str,
    response: dict,
) -> None:
    """
    Mark the upload as completed.

    Only the request that reserved the key can complete it.
    """

    completed_data = json.dumps({
        "state": "completed",
        "response": response,
    })

    lua_script = """
    if redis.call('GET', KEYS[1]) == ARGV[1] then
        redis.call('SET', KEYS[1], ARGV[2], 'EX', ARGV[3])
        return 1
    end

    return 0
    """

    reservation_data = json.dumps({
        "state": "processing",
        "owner": owner_token,
    })

    try:
        result = redis_client.eval(
            lua_script,
            1,
            redis_key,
            reservation_data,
            completed_data,
            IDEMPOTENCY_TTL,
        )

        if result != 1:
            raise IdempotencyCacheError(
                "Idempotency reservation expired or was replaced."
            )

    except RedisError as exc:
        raise IdempotencyCacheError(
            "Unable to complete idempotency record."
        ) from exc


def release_idempotency_key(
    redis_key: str,
    owner_token: str,
) -> None:
    """
    Delete the reservation only if this request owns it.
    """

    reservation_data = json.dumps({
        "state": "processing",
        "owner": owner_token,
    })

    lua_script = """
    if redis.call('GET', KEYS[1]) == ARGV[1] then
        return redis.call('DEL', KEYS[1])
    end

    return 0
    """

    try:
        redis_client.eval(
            lua_script,
            1,
            redis_key,
            reservation_data,
        )
    except RedisError:
        # Do not hide the original upload exception.
        pass