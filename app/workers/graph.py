"""
Build the knowledge graph for one document version, in batches.
Progress and the entity list are saved in MongoDB, so a retry resumes.
"""
import logging
from uuid import UUID

from app.core.config import settings
from app.core.postgres import SessionLocal
from app.repositories.document_processing_repository import (
    get_document_processing_context,
)
from app.repositories.graph import graph_repository
from app.repositories.mongo import graph_job_repository as job_repo
from app.repositories.mongo.chunk_repository import get_document_chunks
from app.services.ai.graph_extraction_service import extract, merge

logger = logging.getLogger(__name__)


def process_document_graph(payload: dict) -> dict:
    org_id = UUID(payload["org_id"])
    document_id = UUID(payload["document_id"])
    version = int(payload["version"])

    with SessionLocal() as db:
        context = get_document_processing_context(
            db=db, org_id=org_id, document_id=document_id, version=version,
        )
    if context is None:
        return {"status": "skipped", "reason": "document_not_found"}

    chunks = get_document_chunks(org_id=org_id, document_id=document_id, version=version)
    if not chunks:
        raise ValueError("No chunks found for this document version.")

    state = job_repo.get_state(org_id, document_id, version)

    size = settings.graph_batch_size
    # Resume only a partly finished job. Enqueueing resets "next" to 0,
    # so a deliberate rebuild starts clean.
    if not state or not state.get("next") or state.get("batch_size") != size:
        graph_repository.delete_document_graph(str(org_id), str(document_id))
        state = {"next": 0, "entities": []}

    job_repo.set_state(
        org_id, document_id, version,
        status="processing", error=None, chunks_total=len(chunks),
        chunks_done=min(state["next"], len(chunks)),
    )

    # Stored as a list because entity keys may contain "." or "$".
    registry = {key: value for key, value in state["entities"]}

    for start in range(state["next"], len(chunks), size):
        batch = chunks[start:start + size]
        previous = chunks[start - 1]["text"] if start else ""

        result = extract(context["title"], registry, previous, batch)
        #merge combines repeat entities using names and aliases
        entities, mentions, relations = merge(registry, result, batch)

        graph_repository.save_batch(
            str(org_id), str(document_id), version, context["title"],
            [{"id": str(c["_id"]), "index": c["chunk_index"]} for c in batch],
            entities, mentions, relations,
        )
        job_repo.set_state(
            org_id, document_id, version,
            status="processing", batch_size=size, next=start + size,
            chunks_done=min(start + size, len(chunks)),
            entities=[[k, v] for k, v in registry.items()],
        )
        logger.info("Graph batch done: document=%s chunks=%s-%s entities=%s relations=%s",
                    document_id, start, start + len(batch) - 1,
                    len(entities), len(relations))

    job_repo.set_state(
        org_id, document_id, version,
        status="completed", chunks_done=len(chunks), error=None,
    )

    # The document may have been deleted while we were working.
    with SessionLocal() as db:
        still_there = get_document_processing_context(
            db=db, org_id=org_id, document_id=document_id, version=version,
        )
    if still_there is None:
        graph_repository.delete_document_graph(str(org_id), str(document_id))

    return {"status": "completed", "chunks": len(chunks), "entities": len(registry)}


def on_graph_failure(job, connection, exception_type, exception_value, traceback):
    """Called by RQ after the retries are used up."""
    try:
        payload = job.args[0]
        job_repo.set_state(
            UUID(payload["org_id"]), UUID(payload["document_id"]),
            int(payload["version"]),
            status="failed", error=str(exception_value)[:2000],
        )
    except Exception:
        logger.exception("Could not record graph job failure.")

