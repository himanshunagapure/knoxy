
from uuid import UUID

from sqlalchemy import select, desc
from sqlalchemy.orm import Session

from app.models.documents import Document


def create_document(
    db: Session,
    org_id: UUID,
    title: str,
    file_type: str,
    created_by: UUID,
    idempotency_key: str | None = None,
) -> Document:
    document = Document(
        org_id=org_id,
        title=title,
        file_type=file_type,
        created_by=created_by,
        idempotency_key=idempotency_key,
    )

    db.add(document)
    # Flush because the repository performs database operations, but the service owns the transaction.
    db.flush()

    return document


def get_document(
    db: Session,
    document_id: UUID,
    org_id: UUID,
) -> Document | None:
    statement = select(Document).where(
        Document.id == document_id,
        Document.org_id == org_id,
    )

    return db.scalar(statement)

def get_document_by_idempotency_key(
    db: Session,
    org_id: UUID,
    idempotency_key: str,
) -> Document | None:

    statement = select(Document).where(
        Document.org_id == org_id,
        Document.idempotency_key == idempotency_key,
    )

    return db.scalar(statement)


def get_organization_documents(
    db: Session,
    org_id: UUID,
    limit: int = 20,
    offset: int = 0,
) -> list[Document]:
    statement = (
        select(Document)
        .where(Document.org_id == org_id)
        .order_by(desc(Document.created_at))
        .limit(limit)
        .offset(offset)
    )

    return list(db.scalars(statement).all())


def update_document(
    db: Session,
    document: Document,
    title: str | None = None,
    status: str | None = None,
) -> Document:
    if title is not None:
        document.title = title

    if status is not None:
        document.status = status

    db.flush()

    return document


def delete_document(
    db: Session,
    document: Document,
) -> None:
    db.delete(document)
    db.flush()
