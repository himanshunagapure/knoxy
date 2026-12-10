import argparse
import logging
import os
import socket

from rq import SimpleWorker, Worker

from app.core.queue import (
    document_ingestion_queue,
    worker_smoke_queue,
    rq_redis_connection,
)
from app.workers.health import check_worker_dependencies


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


def get_worker_class():
    # Picking the Right Worker for the OS
    if os.name == "nt":
        logger.info("Windows detected. Using RQ SimpleWorker.")
        return SimpleWorker
    logger.info("Unix-like operating system detected. Using RQ Worker.")
    return Worker


def main():
    parser = argparse.ArgumentParser(description="Knoxy RQ background worker")
    parser.add_argument(
        "--smoke-only",
        action="store_true",
        help="Listen only to the worker smoke-test queue",
    )
    args = parser.parse_args()

    worker_name = f"knoxy-worker-{socket.gethostname()}"
    logger.info("Starting Knoxy background worker")

    try:
        dependencies = check_worker_dependencies()
        logger.info("Worker dependencies: %s", dependencies)

        if args.smoke_only:
            queues = [worker_smoke_queue]
            logger.info("Smoke-test mode: %s", worker_smoke_queue.name)
        else:
            queues = [document_ingestion_queue]
            logger.info("Listening on: %s", document_ingestion_queue.name)

        worker = get_worker_class()(
            queues,
            connection=rq_redis_connection,
            name=worker_name,
        )

        logger.info("Worker %s is ready", worker_name)
        # RQ's scheduler is required for Retry(interval=[...]).
        worker.work(with_scheduler=not args.smoke_only)

    except KeyboardInterrupt:
        logger.info("Worker stopped by user")
    except Exception:
        logger.exception("Worker startup or execution failed")
        raise
    finally:
        logger.info("Closing worker Redis connection")
        rq_redis_connection.close()


if __name__ == "__main__":
    main()
