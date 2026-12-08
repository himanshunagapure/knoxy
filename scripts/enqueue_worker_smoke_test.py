import logging

from app.core.queue import worker_smoke_queue
from app.workers.tasks import worker_smoke_test


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


def main():
    job = worker_smoke_queue.enqueue(
        worker_smoke_test,
        "Knoxy background worker is working!",
        job_timeout=60,
        result_ttl=3600,
        failure_ttl=86400,
    )

    logger.info(
        "Smoke-test job submitted. Job ID: %s",
        job.id,
    )

    print("Job ID:", job.id)
    print("Queue:", worker_smoke_queue.name)


if __name__ == "__main__":
    main()