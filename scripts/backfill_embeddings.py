
import logging

from sqlalchemy import select

from app.core.postgres import SessionLocal

from app.models.documents import Document
from app.models.document_version import DocumentVersion

from app.workers.embedding import process_document_embeddings

from app.repositories.mongo.embedding_job_repository import (
    update_embedding_job,
)


logging.basicConfig(level=logging.INFO)

logger = logging.getLogger(__name__)


def backfill_embeddings():
    """
    Generate embeddings for all ready document versions.

    This directly executes the embedding pipeline rather than
    adding each existing document to the RQ queue.
    """

    statement = (
        select(
            Document.org_id,
            Document.id,
            DocumentVersion.version,
        )
        .join(
            DocumentVersion,
            DocumentVersion.document_id == Document.id,
        )
        .where(Document.status == "ready")
        .order_by(
            Document.created_at,
            DocumentVersion.version,
        )
    )

    with SessionLocal() as db:
        rows = db.execute(statement).all()

    logger.info("Found %s ready document versions.", len(rows))

    completed = 0
    failed = 0
    skipped = 0

    for row in rows:
        org_id = row.org_id
        document_id = row.id
        version = row.version

        logger.info(
            "Embedding document=%s version=%s",
            document_id,
            version,
        )

        try:
            result = process_document_embeddings({
                "org_id": str(org_id),
                "document_id": str(document_id),
                "version": version,
            })

            if result["status"] == "completed":
                completed += 1

        except LookupError as exc:
            skipped += 1
            logger.warning(
                "Skipping document %s version %s: %s",
                document_id,
                version,
                exc,
            )

        except Exception as exc:
            failed += 1

            logger.exception(
                "Backfill failed for document=%s version=%s",
                document_id,
                version,
            )

            try:
                update_embedding_job(
                    org_id=org_id,
                    document_id=document_id,
                    version=version,
                    status="failed",
                    details={
                        "error": str(exc)[:4000],
                    },
                )
            except Exception:
                logger.exception(
                    "Could not update embedding job status."
                )

    print("\nEmbedding backfill completed.")
    print("Completed:", completed)
    print("Failed:", failed)
    print("Skipped:", skipped)


if __name__ == "__main__":
    backfill_embeddings()
