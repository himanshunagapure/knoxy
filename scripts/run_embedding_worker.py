
import logging
import os
import socket

from rq import SimpleWorker, Worker

from app.core.queue import (
    embedding_queue,
    rq_redis_connection,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logger = logging.getLogger(__name__)


def get_worker_class():
    if os.name == "nt":
        logger.info("Windows detected. Using RQ SimpleWorker.")
        return SimpleWorker

    return Worker


def main():
    worker_name = (
        f"knoxy-embedding-worker-{socket.gethostname()}"
    )

    worker = None

    logger.info("Starting Knoxy embedding worker.")

    try:
        worker = get_worker_class()(
            [embedding_queue],
            connection=rq_redis_connection,
            name=worker_name,
        )

        logger.info(
            "Listening on embedding queue: %s",
            embedding_queue.name,
        )

        worker.work(with_scheduler=True)

    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received. Shutting down.")

    except Exception:
        logger.exception("Embedding worker failed.")
        raise

    finally:
        try:
            rq_redis_connection.close()
            logger.info("Embedding worker shutdown complete.")

        except Exception:
            logger.exception(
                "Failed to close Redis connection."
            )

        logger.info("Embedding worker shutdown complete.")


if __name__ == "__main__":
    main()
