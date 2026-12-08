import logging

from sqlalchemy import select

from app.core.postgres import SessionLocal

from app.models.documents import Document
from app.models.document_version import DocumentVersion

from app.repositories.document_search_repository import (
    upsert_document_search_content,
)

from app.services.document_extraction_service import (
    extract_document_text,
)

from app.services.search_service import (
    invalidate_org_search_cache,
)


logging.basicConfig(level=logging.INFO)

logger = logging.getLogger(__name__)


def main():

    indexed = 0
    skipped = 0

    with SessionLocal() as db:

        statement = (
            select(Document, DocumentVersion)
            .join(
                DocumentVersion,
                DocumentVersion.document_id == Document.id,
            )
            .where(
                Document.status == "ready",
                Document.version == DocumentVersion.version,
            )
        )

        rows = db.execute(statement).all()

        logger.info(
            "Found %s ready document versions.",
            len(rows),
        )

        for document, version_record in rows:

            try:

                extracted_text = extract_document_text(
                    storage_path=version_record.storage_path,
                    file_type=document.file_type,
                )

                if not extracted_text.strip():
                    skipped += 1
                    logger.warning(
                        "Empty extracted text for document=%s",
                        document.id,
                    )
                    continue

                upsert_document_search_content(
                    db=db,
                    org_id=document.org_id,
                    document_id=document.id,
                    version=version_record.version,
                    title=document.title,
                    content=extracted_text,
                )

                db.commit()

                invalidate_org_search_cache(document.org_id)

                indexed += 1

                logger.info(
                    "Indexed document=%s version=%s",
                    document.id,
                    version_record.version,
                )

            except Exception:

                db.rollback()

                skipped += 1

                logger.exception(
                    "Could not index document=%s",
                    document.id,
                )

    logger.info(
        "Search backfill completed. Indexed=%s Skipped=%s",
        indexed,
        skipped,
    )


if __name__ == "__main__":
    main()