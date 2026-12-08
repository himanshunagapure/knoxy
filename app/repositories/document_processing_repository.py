from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.documents import Document
from app.models.document_version import DocumentVersion


def get_document_processing_context(
    db: Session,
    org_id: UUID,
    document_id: UUID,
    version: int,
) -> dict | None:
    """Return authoritative file metadata for one tenant-scoped version."""
    statement = (
        select(
            Document.id.label("document_id"),
            Document.org_id.label("org_id"),
            Document.file_type.label("file_type"),
            Document.title.label("title"),
            Document.status.label("document_status"),
            DocumentVersion.version.label("version"),
            DocumentVersion.storage_path.label("storage_path"),
            DocumentVersion.size_bytes.label("size_bytes"),
        )
        .join(
            DocumentVersion,
            DocumentVersion.document_id == Document.id,
        )
        .where(
            Document.id == document_id,
            Document.org_id == org_id,
            DocumentVersion.version == version,
        )
    )
    row = db.execute(statement).mappings().first()
    return dict(row) if row else None


def update_document_processing_status(
    db: Session,
    org_id: UUID,
    document_id: UUID,
    status: str,
) -> bool:
    """Update processing status without crossing organization boundaries."""
    if status not in {"pending", "processing", "ready", "failed"}:
        raise ValueError(f"Unsupported document status: {status}")

    result = db.execute(
        update(Document)
        .where(
            Document.id == document_id,
            Document.org_id == org_id,
        )
        .values(status=status)
    )
    db.flush()
    return result.rowcount == 1
