
from sqlalchemy import text

from app.core.postgres import engine
from app.core.mongodb import mongo_client
from app.core.redis import redis_client


def test_postgresql():
    try:
        with engine.connect() as connection:
            result = connection.execute(text("SELECT 1"))
            print("PostgreSQL: CONNECTED", result.scalar())
    except Exception as error:
        print("PostgreSQL: FAILED", error)


def test_mongodb():
    try:
        result = mongo_client.admin.command("ping")
        print("MongoDB: CONNECTED", result)
    except Exception as error:
        print("MongoDB: FAILED", error)

def test_redis():
    try:
        result = redis_client.ping()
        print("Redis: CONNECTED", result)
    except Exception as error:
        print("Redis: FAILED", error)


if __name__ == "__main__":
    test_postgresql()
    test_mongodb()
    test_redis()

    engine.dispose()
    mongo_client.close()
    redis_client.close()
