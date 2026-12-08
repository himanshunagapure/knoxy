import logging

from app.workers.health import check_worker_dependencies
from app.core.mongodb import close_mongodb
from app.core.queue import rq_redis_connection


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)


def main():
    try:
        result = check_worker_dependencies()

        print("Worker dependency check successful!")

        for service, status in result.items():
            print(f"{service}: {status}")

    finally:
        close_mongodb()
        rq_redis_connection.close()


if __name__ == "__main__":
    main()