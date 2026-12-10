import os
from pathlib import Path
from uuid import uuid4

import pytest
from rq import SimpleWorker

from app.core.config import settings
from app.core.postgres import SessionLocal
from app.core.queue import document_ingestion_queue, rq_redis_connection
from app.models.documents import Document
from app.models.document_version import DocumentVersion
from app.models.organization import Organization
from app.models.user import User
from app.repositories.mongo.chunk_repository import (
    count_document_chunks,
    delete_document_chunks,
)
from app.repositories.mongo.embedding_job_repository import (
    delete_embedding_job,
)
from app.repositories.mongo.processing_result_repository import (
    delete_processing_result,
    get_processing_result,
)
from app.workers.ingest import process_document

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_INGESTION_INTEGRATION") != "1",
    reason="Set RUN_INGESTION_INTEGRATION=1 to run live-service ingestion test.",
)


def test_real_rq_ingestion_pipeline_end_to_end():
    """
    Exercises the real RQ queue, Redis lock, PostgreSQL metadata,
    local storage, text extraction, LangChain chunking and MongoDB writes.
    Requires the project's local PostgreSQL, Redis and MongoDB services.
    """
    org_id = uuid4()
    user_id = uuid4()
    document_id = uuid4()
    job_id = f"knoxy-e2e-{uuid4().hex}"
    event_id = f"e2e-{uuid4().hex}"
    relative_path = Path(str(org_id)) / str(document_id) / "integration.txt"
    absolute_path = settings.storage_dir / relative_path
    absolute_path.parent.mkdir(parents=True, exist_ok=True)

    text_content = (
        "Knoxy end-to-end ingestion test. "
        "This text should be extracted, split into chunks, "
        "stored in MongoDB, and reflected as ready in PostgreSQL. "
    ) * 30

    absolute_path.write_text(text_content, encoding="utf-8")

    try:
        with SessionLocal() as db:
            organization = Organization(
                id=org_id,
                slug=f"e2e-{org_id.hex}",
                name="Knoxy E2E Test",
            )
            user = User(
                id=user_id,
                email=f"{user_id.hex}@example.test",
                hashed_password=None,
            )
            db.add_all([organization, user])
            db.flush()

            document = Document(
                id=document_id,
                org_id=org_id,
                title="Ingestion E2E",
                file_type="txt",
                status="pending",
                created_by=user_id,
                version=1,
            )
            db.add(document)
            db.flush()

            db.add(
                DocumentVersion(
                    document_id=document_id,
                    version=1,
                    storage_path=relative_path.as_posix(),
                    size_bytes=absolute_path.stat().st_size,
                    created_by=user_id,
                )
            )
            db.commit()

        payload = {
            "org_id": str(org_id),
            "document_id": str(document_id),
            "version": 1,
            "storage_path": relative_path.as_posix(),
            "file_type": "txt",
            "_outbox_event_id": event_id,
        }

        job = document_ingestion_queue.enqueue(
            process_document,
            payload,
            job_id=job_id,
            job_timeout=300,
            result_ttl=600,
            failure_ttl=600,
        )

        worker = SimpleWorker(
            [document_ingestion_queue],
            connection=rq_redis_connection,
        )
        # worker.work(burst=True)

        # job.refresh()
        # assert job.is_finished
        ###########################################
        worker.work(burst=True)

        job.refresh()

        print("\n========== RQ DEBUG INFORMATION ==========")
        print("Job ID:", job.id)
        print("Job status:", job.get_status(refresh=True))
        print("Job result:", job.result)
        print("Job exception:", job.exc_info)
        print("Queue count:", document_ingestion_queue.count)
        print("Job IDs still in queue:", document_ingestion_queue.job_ids)

        from rq.registry import FailedJobRegistry, StartedJobRegistry

        failed_registry = FailedJobRegistry(
            queue=document_ingestion_queue,
            connection=rq_redis_connection,
        )

        started_registry = StartedJobRegistry(
            queue=document_ingestion_queue,
            connection=rq_redis_connection,
        )

        print("Failed job IDs:", failed_registry.get_job_ids())
        print("Started job IDs:", started_registry.get_job_ids())
        print("==========================================\n")

        assert job.is_finished
        ###############################################

        with SessionLocal() as db:
            stored_document = db.get(Document, document_id)
            assert stored_document is not None
            assert stored_document.status == "ready"

        assert count_document_chunks(org_id, document_id, version=1) > 0

        processing_result = get_processing_result(org_id, document_id)
        assert processing_result is not None
        assert processing_result["status"] == "completed"
        assert processing_result["version"] == 1

    finally:
        try:
            delete_document_chunks(org_id, document_id)
            delete_processing_result(org_id, document_id)
        except Exception:
            pass
        try:
            delete_embedding_job(
                org_id,
                document_id,
                version=1,
            )
        except Exception:
            pass
        try:
            with SessionLocal() as db:
                document = db.get(Document, document_id)
                if document is not None:
                    db.delete(document)
                user = db.get(User, user_id)
                if user is not None:
                    db.delete(user)
                organization = db.get(Organization, org_id)
                if organization is not None:
                    db.delete(organization)
                db.commit()
        except Exception:
            pass

        absolute_path.unlink(missing_ok=True)
        try:
            absolute_path.parent.rmdir()
            absolute_path.parent.parent.rmdir()
        except OSError:
            pass

        try:
            job = document_ingestion_queue.fetch_job(job_id)
            if job is not None:
                job.delete()
        except Exception:
            pass
