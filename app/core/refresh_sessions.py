
from app.core.redis import redis_client

# Called when a user logs in and gets their first refresh/session token.
# Registers a new session token and links it to a token "family" (login chain).
# KEYS[1]: new session hash key (e.g., "session:<jti>")
# KEYS[2]: family set key holding all token IDs in this chain
# ARGV[1]: user_id
# ARGV[2]: family_id
# ARGV[3]: TTL (expiration time in seconds)
# ARGV[4]: new token ID (jti) to add to the family set
REGISTER_SESSION_SCRIPT = """
redis.call(
    'HSET', KEYS[1],
    'user_id', ARGV[1],
    'family_id', ARGV[2],
    'status', 'active'
)
redis.call('EXPIRE', KEYS[1], ARGV[3])

redis.call('SADD', KEYS[2], ARGV[4])
redis.call('EXPIRE', KEYS[2], ARGV[3])

return 1
"""

# Rotates an active session token into a new one, or revokes the whole family
# if an already-used token is replayed (token reuse detection).
# KEYS[1]: current/old session hash key
# KEYS[2]: family set key holding all token IDs in this chain
# KEYS[3]: new session hash key to create
# ARGV[1]: expected user_id
# ARGV[2]: expected family_id
# ARGV[3]: TTL (expiration time in seconds) for the new session
# ARGV[4]: new token ID (jti) to add to the family set
ROTATE_SESSION_SCRIPT = """
local old_key = KEYS[1]
local family_key = KEYS[2]
local new_key = KEYS[3]

local user_id = redis.call('HGET', old_key, 'user_id')
local stored_family = redis.call('HGET', old_key, 'family_id')
local status = redis.call('HGET', old_key, 'status')

if not status then
    return -1
end

if user_id ~= ARGV[1] or stored_family ~= ARGV[2] then
    return -2
end

if status == 'used' then
    local members = redis.call('SMEMBERS', family_key)

    for _, jti in ipairs(members) do
        local key = 'session:' .. jti

        if redis.call('EXISTS', key) == 1 then
            redis.call('HSET', key, 'status', 'revoked')
        end
    end

    return 0
end

if status ~= 'active' then
    return -3
end

redis.call('HSET', old_key, 'status', 'used')

redis.call(
    'HSET', new_key,
    'user_id', ARGV[1],
    'family_id', ARGV[2],
    'status', 'active'
)
redis.call('EXPIRE', new_key, ARGV[3])

redis.call('SADD', family_key, ARGV[4])
redis.call('EXPIRE', family_key, ARGV[3])

return 1
"""

# Revokes all sessions belonging to the same token family after verifying
# the target session belongs to the expected user and family.
# KEYS[1]: target session hash key
# KEYS[2]: family set key holding all token IDs in this chain
# ARGV[1]: expected user_id
# ARGV[2]: expected family_id
REVOKE_FAMILY_SCRIPT = """
local session_key = KEYS[1]
local family_key = KEYS[2]

local user_id = redis.call('HGET', session_key, 'user_id')
local stored_family = redis.call('HGET', session_key, 'family_id')
local status = redis.call('HGET', session_key, 'status')

-- Session does not exist
if not status then
    return -1
end

-- Token does not belong to this user/family
if user_id ~= ARGV[1] or stored_family ~= ARGV[2] then
    return -1
end

local members = redis.call('SMEMBERS', family_key)

for _, jti in ipairs(members) do
    local key = 'session:' .. jti

    if redis.call('EXISTS', key) == 1 then
        redis.call('HSET', key, 'status', 'revoked')
    end
end

return 1
"""


def register_refresh_session(
    user_id: str,
    jti: str,
    family_id: str,
    ttl_seconds: int,
) -> None:
    redis_client.eval(
        REGISTER_SESSION_SCRIPT,
        2,
        f"session:{jti}",
        f"session-family:{family_id}",
        user_id,
        family_id,
        ttl_seconds,
        jti,
    )


def rotate_refresh_session(
    user_id: str,
    old_jti: str,
    new_jti: str,
    family_id: str,
    ttl_seconds: int,
) -> int:
    return int(
        redis_client.eval(
            ROTATE_SESSION_SCRIPT,
            3,
            f"session:{old_jti}",
            f"session-family:{family_id}",
            f"session:{new_jti}",
            user_id,
            family_id,
            ttl_seconds,
            new_jti,
        )
    )


def revoke_refresh_family(
    user_id: str,
    jti: str,
    family_id: str,
) -> bool:
    result = redis_client.eval(
        REVOKE_FAMILY_SCRIPT,
        2,
        f"session:{jti}",
        f"session-family:{family_id}",
        user_id,
        family_id,
    )

    if int(result) == -1:
        return False

    return True
