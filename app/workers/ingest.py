import logging
from datetime import datetime, timezone
from uuid import UUID

from app.core.postgres import SessionLocal
from app.core.worker_lock import (
    acquire_document_lock,
    release_document_lock,
)
from app.repositories.document_processing_repository import (
    get_document_processing_context,
    update_document_processing_status,
)
from app.repositories.mongo.chunk_repository import save_document_chunks
from app.repositories.mongo.processing_result_repository import (
    get_processing_result,
    save_processing_result,
)
from app.repositories.mongo.dead_letter_repository import save_dead_letter
from app.services.chunking_service import chunk_text, count_tokens
from app.services.document_extraction_service import extract_document_text

from app.repositories.document_search_repository import (
    upsert_document_search_content,
)

from app.services.search_service import (
    invalidate_org_search_cache,
)

from app.services.graph_job_service import enqueue_document_graph
from app.services.embedding_job_service import (
    enqueue_document_embedding,
)

logger = logging.getLogger(__name__)


class IngestionPayloadError(ValueError):
    pass


class DocumentVersionNotFound(LookupError):
    pass


def _parse_payload(payload: dict) -> tuple[UUID, UUID, int, str | None]:
    if not isinstance(payload, dict):
        raise IngestionPayloadError("Ingestion payload must be an object.")

    try:
        org_id = UUID(str(payload["org_id"]))
        document_id = UUID(str(payload["document_id"]))
        version = int(payload["version"])
    except (KeyError, TypeError, ValueError) as exc:
        raise IngestionPayloadError(
            "Payload must contain valid org_id, document_id and version."
        ) from exc

    if version < 1:
        raise IngestionPayloadError("Document version must be >= 1.")

    event_id = payload.get("_outbox_event_id")
    return org_id, document_id, version, str(event_id) if event_id else None


def _set_status(org_id: UUID, document_id: UUID, status: str) -> None:
    with SessionLocal() as db:
        update_document_processing_status(
            db=db,
            org_id=org_id,
            document_id=document_id,
            status=status,
        )
        db.commit()


def process_document(payload: dict) -> dict:
    """
    Full ingestion pipeline:
    PostgreSQL metadata -> extraction -> LangChain chunks -> MongoDB -> ready.
    RQ retries raised exceptions; terminal failures are handled by the callback.
    """
    # 1. Validate the job data
    org_id, document_id, version, event_id = _parse_payload(payload)

    #2. Take a lock in Redis for this exact (org, document, version).
    # If another worker already holds it → skip. (No two workers process the same file at once.)
    lock = acquire_document_lock(org_id, document_id, version)
    if lock is None:
        logger.info(
            "Ingestion already running; duplicate job skipped "
            "(org=%s document=%s version=%s)",
            org_id, document_id, version,
        )
        return {
            "status": "skipped",
            "reason": "already_processing",
            "document_id": str(document_id),
            "version": version,
        }

    try:
        # 3. Check if already done. If a "completed" result for this version exists → skip, just make sure status is ready. (Safe to run twice.)

        existing_result = get_processing_result(org_id, document_id)
        if (
            existing_result
            and existing_result.get("status") == "completed"
            and int(existing_result.get("version", 0)) == version
        ):
            _set_status(org_id, document_id, "ready")

            # Repair or schedule the independent embedding job.
            enqueue_document_embedding(
                org_id=org_id,
                document_id=document_id,
                version=version,
            )
            enqueue_document_graph(
                org_id=org_id,
                document_id=document_id,
                version=version,
            )

            return {
                "status": "skipped",
                "reason": "already_completed",
                "document_id": str(document_id),
                "version": version,
            }

        # 4. Ask PostgreSQL for the truth: file path and type come from the database, not from the job message (the message could be stale or tampered with).
        # Read authoritative path and file type from PostgreSQL.
        with SessionLocal() as db:
            context = get_document_processing_context(
                db=db,
                org_id=org_id,
                document_id=document_id,
                version=version,
            )

        if context is None:
            raise DocumentVersionNotFound(
                "Document/version was not found in this organization."
            )

        # 5. Set status → processing
        _set_status(org_id, document_id, "processing")

        # 6. Extract text
        extracted_text = extract_document_text(
            storage_path=context["storage_path"],
            file_type=context["file_type"],
        )

        #7. Chunk Text
        chunks = chunk_text(extracted_text)

        if not chunks:
            raise ValueError("Document extraction produced no text chunks.")

        # 8. Save chunks to MongoDB (upsert: re-running never duplicates; leftover old chunks are removed)
        saved_count = save_document_chunks(
            org_id=org_id,
            document_id=document_id,
            version=version,
            chunks=chunks,
        )

        total_tokens = count_tokens(extracted_text)

        # 9. Save extracted text for PostgreSQL full-text search in document_search table
        with SessionLocal() as db:

            upsert_document_search_content(
                db=db,
                org_id=org_id,
                document_id=document_id,
                version=version,
                title=context["title"],
                content=extracted_text,
            )

            db.commit()


        # 10. Clear the org's search cache so new content is findable right away.
        invalidate_org_search_cache(org_id)

        # 11. Save completion metadata in MongoDB before exposing the document as ready.
        save_processing_result(
            org_id,
            document_id,
            {
                "status": "completed",
                "event_id": event_id,
                "version": version,
                "file_type": context["file_type"],
                "character_count": len(extracted_text),
                "token_count": total_tokens,
                "chunk_count": saved_count,
                "completed_at": datetime.now(timezone.utc),
                "error": None,
            },
        )

        _set_status(org_id, document_id, "ready")

        # Schedule AI indexing independently.
        # Failure here must not make document ingestion fail.
        enqueue_document_embedding(
            org_id=org_id,
            document_id=document_id,
            version=version,
        )
        enqueue_document_graph(
            org_id=org_id,
            document_id=document_id,
            version=version,
        )

        logger.info(
            "Document ingestion completed: org=%s document=%s "
            "version=%s chunks=%s",
            org_id, document_id, version, saved_count,
        )

        return {
            "status": "completed",
            "org_id": str(org_id),
            "document_id": str(document_id),
            "version": version,
            "character_count": len(extracted_text),
            "token_count": total_tokens,
            "chunk_count": saved_count,
        }

    except Exception:
        logger.exception(
            "Document ingestion attempt failed: org=%s document=%s version=%s",
            org_id, document_id, version,
        )
        # Leave status as processing while RQ retries. The terminal
        # failure callback changes it to failed after retries are exhausted.
        raise

    finally:
        # 12. Release the lock (only if this worker still owns it)
        release_document_lock(lock)


def on_ingestion_failure(job, connection, exception_type, exception_value, traceback):
    """
    RQ terminal-failure callback. Called only after configured retries are
    exhausted. It marks PostgreSQL failed and records a MongoDB dead letter.
    """
    try:
        payload = job.args[0] if job.args else {}
        org_id, document_id, version, event_id = _parse_payload(payload)

        _set_status(org_id, document_id, "failed")

        save_processing_result(
            org_id,
            document_id,
            {
                "status": "failed",
                "event_id": event_id,
                "version": version,
                "error": str(exception_value)[:4000],
            },
        )

        if event_id:
            save_dead_letter(
                event_id=event_id,
                org_id=str(org_id),
                document_id=str(document_id),
                version=version,
                error=str(exception_value),
                payload=payload,
            )

        logger.error(
            "Ingestion moved to dead-letter handling: document=%s version=%s",
            document_id, version,
        )

    except Exception:
        # A callback failure must be visible in worker logs. RQ's failed
        # registry remains a second source of failure information.
        logger.exception("Could not persist terminal ingestion failure.")
        raise
