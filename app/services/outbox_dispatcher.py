import logging
from uuid import UUID

from redis.exceptions import RedisError
from rq import Retry, Callback
from rq.exceptions import DuplicateJobError

from app.core.queue import document_ingestion_queue
from app.core.postgres import SessionLocal
from app.workers.ingest import on_ingestion_failure

from app.repositories.outbox_repository import (
    claim_pending_events,
    mark_event_published,
    mark_event_publish_failed,
)


logger = logging.getLogger(__name__)


MAX_PUBLISH_ATTEMPTS = 5
OUTBOX_BATCH_SIZE = 10
OUTBOX_LOCK_SECONDS = 60

# RQ retries the initial execution up to three additional times.
INGESTION_RETRY = Retry(max=3, interval=[10, 30, 60])

EVENT_HANDLERS = {
    "document.uploaded": "app.workers.ingest.process_document",
}


def enqueue_event(event: dict) -> None:
    """
    Convert an outbox event into an RQ job.

    The deterministic job ID helps avoid duplicate queue
    entries if the dispatcher restarts after enqueueing.
    """

    event_id = event["id"]
    event_type = event["event_type"]
    job_function = EVENT_HANDLERS.get(event_type)

    if job_function is None:
        raise ValueError(f"Unsupported outbox event type: {event_type}")

    job_id = f"outbox-{event_id}"
    payload = dict(event["payload"])
    payload["_outbox_event_id"] = str(event_id)

    try:
        document_ingestion_queue.enqueue(
            job_function,
            payload,
            job_id=job_id,
            job_timeout=1200,
            result_ttl=86400,
            failure_ttl=604800,
            retry=INGESTION_RETRY,
            on_failure=Callback(on_ingestion_failure),
        )

    except DuplicateJobError:
        # If the job already exists, treat it as successfully
        # queued. Worker idempotency will be implemented in M4.9.
        existing_job = document_ingestion_queue.fetch_job(job_id)

        if existing_job is None:
            raise

        logger.info(
            "RQ job already exists for outbox event %s",
            event_id,
        )


def dispatch_batch(
    batch_size: int = OUTBOX_BATCH_SIZE,
) -> int:
    """
    Claim outbox events, enqueue them, and update their status.

    Returns the number of events successfully published.
    """

    # Phase 1: Claim events in PostgreSQL.
    with SessionLocal() as db:
        events = claim_pending_events(
            db=db,
            batch_size=batch_size,
            lock_seconds=OUTBOX_LOCK_SECONDS,
        )

        db.commit()

    if not events:
        return 0

    published_count = 0

    # Phase 2: Publish each event to RQ.
    for event in events:
        event_id = UUID(event["id"])

        try:
            enqueue_event(event)

            # Phase 3: Mark the event as published.
            with SessionLocal() as db:
                updated = mark_event_published(
                    db=db,
                    event_id=event_id,
                )

                db.commit()

            if updated:
                published_count += 1

                logger.info(
                    "Outbox event %s published successfully",
                    event_id,
                )

        except Exception as exc:
            logger.exception(
                "Failed to publish outbox event %s",
                event_id,
            )

            # Phase 4: Schedule retry or mark permanently failed.
            try:
                with SessionLocal() as db:
                    mark_event_publish_failed(
                        db=db,
                        event_id=event_id,
                        attempts=event["attempts"],
                        error_message=str(exc),
                        max_attempts=MAX_PUBLISH_ATTEMPTS,
                    )

                    db.commit()

            except Exception:
                logger.exception(
                    "Could not update failed outbox event %s. "
                    "Its lock will expire and another dispatcher "
                    "can retry it.",
                    event_id,
                )

    return published_count