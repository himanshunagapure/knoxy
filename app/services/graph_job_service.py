import logging
from uuid import UUID

from rq import Callback, Retry

from app.core.config import settings
from app.core.queue import graph_queue
from app.repositories.graph import graph_repository
from app.repositories.mongo import graph_job_repository as job_repo
from app.workers.graph import on_graph_failure

logger = logging.getLogger(__name__)


def enqueue_document_graph(org_id: UUID, document_id: UUID, version: int) -> bool:
    """Queue graph building. Never breaks ingestion."""
    if not settings.graph_enabled:
        return False

    job_id = f"graph-{org_id}-{document_id}-v{version}"
    try:
        job = graph_queue.fetch_job(job_id)
        if job is not None:
            status = job.get_status()
            if getattr(status, "value", status) in {
                "queued", "started", "deferred", "scheduled"
            }:
                return True
            job.delete()

        # A fresh record: next=0 makes the worker rebuild from scratch.
        job_repo.set_state(
            org_id, document_id, version,
            status="queued", next=0, entities=[], chunks_done=0,
            chunks_total=0, error=None,
        )
        graph_queue.enqueue(
            "app.workers.graph.process_document_graph",
            {"org_id": str(org_id), "document_id": str(document_id), "version": version},
            job_id=job_id,
            job_timeout=3600,
            retry=Retry(max=3, interval=[30, 60, 120]),
            on_failure=Callback(on_graph_failure),
        )
        return True
    except Exception:
        logger.exception("Could not enqueue graph job: %s", job_id)
        try:
            job_repo.set_state(
                org_id, document_id, version,
                status="failed", error="Could not queue the graph job.",
            )
        except Exception:
            logger.exception("Could not record graph queue failure.")
        return False


def remove_document_graph(org_id: UUID, document_id: UUID) -> None:
    """Best-effort cleanup after a document is deleted."""
    if not settings.graph_enabled:
        return
    try:
        graph_repository.delete_document_graph(str(org_id), str(document_id))
        job_repo.delete_for_document(org_id, document_id)
    except Exception:
        logger.exception("Could not delete graph for document %s", document_id)
