
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.documents import Document
from app.models.document_version import DocumentVersion


def get_document_for_update(
    db: Session,
    document_id: UUID,
    org_id: UUID,
) -> Document | None:
    statement = (
        select(Document)
        .where(
            Document.id == document_id,
            Document.org_id == org_id,
        )
        .with_for_update()
    )

    return db.scalar(statement)


def get_next_version_number(
    db: Session,
    document_id: UUID,
) -> int:
    statement = select(
        func.coalesce(func.max(DocumentVersion.version), 0)
    ).where(DocumentVersion.document_id == document_id)

    return db.scalar(statement) + 1


def create_document_version(
    db: Session,
    document_id: UUID,
    version: int,
    storage_path: str,
    size_bytes: int,
    created_by: UUID,
) -> DocumentVersion:
    document_version = DocumentVersion(
        document_id=document_id,
        version=version,
        storage_path=storage_path,
        size_bytes=size_bytes,
        created_by=created_by,
    )

    db.add(document_version)
    db.flush()

    return document_version


def list_document_versions(
    db: Session,
    document_id: UUID,
) -> list[DocumentVersion]:
    statement = (
        select(DocumentVersion)
        .where(DocumentVersion.document_id == document_id)
        .order_by(DocumentVersion.version.desc())
    )

    return list(db.scalars(statement).all())
