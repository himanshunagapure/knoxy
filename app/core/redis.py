from redis import Redis

from app.core.config import settings


# Create Redis client
redis_client = Redis.from_url(
    settings.redis_url,
    decode_responses=True,
    socket_timeout=5,
    health_check_interval=30,
)

def ping_redis():
    """Check whether Redis is reachable."""
    return redis_client.ping()

def close_redis():
    redis_client.close()