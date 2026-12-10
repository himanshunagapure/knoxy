# This service is responsible for adding an embedding job to the queue.
import logging
from uuid import UUID

from rq import Retry, Callback
from rq.exceptions import DuplicateJobError

from app.core.queue import embedding_queue
from app.core.config import settings
from app.repositories.mongo.embedding_job_repository import (
    get_embedding_job,
    update_embedding_job,
)
from app.workers.embedding import on_embedding_failure

logger = logging.getLogger(__name__)


EMBEDDING_RETRY = Retry(
    max=3,
    interval=[30, 60, 120],
)


def enqueue_document_embedding(
    org_id: UUID,
    document_id: UUID,
    version: int,
) -> bool:
    """
    Schedule embedding generation independently of document ingestion.

    Queue failures must not break the existing document-management
    and keyword-search pipeline.
    """

    if version < 1:
        raise ValueError("Version must be >= 1.")

    job_id = (
        f"embedding-{org_id}-{document_id}-v{version}"
    )

    existing_job = embedding_queue.fetch_job(job_id)

    if existing_job is not None:
        status = existing_job.get_status()
        status_value = getattr(status, "value", str(status))

        if status_value in {
            "queued",
            "started",
            "deferred",
            "scheduled",
        }:
            logger.info(
                "Embedding job already exists: %s",
                job_id,
            )
            return True

        if status_value == "finished":
            embedding_record = get_embedding_job(
                org_id,
                document_id,
                version,
            )

            if (
                embedding_record
                and embedding_record.get("status") == "completed"
            ):
                return True

        existing_job.delete()

    update_embedding_job(
        org_id=org_id,
        document_id=document_id,
        version=version,
        status="pending",
        details={
            "model_name": settings.embedding_model_name,
            "indexed_chunks": 0,
            "error": None,
        },
    )

    payload = {
        "org_id": str(org_id),
        "document_id": str(document_id),
        "version": version,
    }

    try:

        embedding_queue.enqueue(
            "app.workers.embedding.process_document_embeddings",
            payload,
            job_id=job_id,
            job_timeout=3600,
            result_ttl=86400,
            failure_ttl=604800,
            retry=EMBEDDING_RETRY,
            on_failure=Callback(on_embedding_failure),
        )

        logger.info(
            "Embedding job queued: org=%s document=%s version=%s",
            org_id,
            document_id,
            version,
        )

        return True

    except DuplicateJobError:
        logger.info(
            "Embedding job was already queued: %s",
            job_id,
        )
        return True

    except Exception as exc:
        logger.exception(
            "Could not enqueue embedding job: %s",
            job_id,
        )

        # Best-effort status update. Neither failure should
        # interrupt document ingestion.
        try:
            update_embedding_job(
                org_id=org_id,
                document_id=document_id,
                version=version,
                status="pending",
                details={
                    "error": str(exc)[:4000],
                },
            )
        except Exception:
            logger.exception(
                "Could not record pending embedding status."
            )

        return False
