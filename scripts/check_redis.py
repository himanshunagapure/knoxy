
from app.core.redis import ping_redis, close_redis


def check_redis():
    try:
        result = ping_redis()
        print("Redis connected:", result)

    finally:
        close_redis()


if __name__ == "__main__":
    check_redis()
