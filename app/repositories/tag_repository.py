
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.tag import Tag
from app.models.document_tag import DocumentTag


def create_tag(
    db: Session,
    org_id: UUID,
    name: str,
) -> Tag:
    tag = Tag(org_id=org_id, name=name)
    db.add(tag)
    db.flush()
    return tag


def get_tag(
    db: Session,
    tag_id: UUID,
    org_id: UUID,
) -> Tag | None:
    statement = select(Tag).where(
        Tag.id == tag_id,
        Tag.org_id == org_id,
    )
    return db.scalar(statement)


def list_organization_tags(
    db: Session,
    org_id: UUID,
) -> list[Tag]:
    statement = (
        select(Tag)
        .where(Tag.org_id == org_id)
        .order_by(Tag.name)
    )
    return list(db.scalars(statement).all())


def attach_tag_to_document(
    db: Session,
    document_id: UUID,
    tag_id: UUID,
) -> DocumentTag:
    association = DocumentTag(
        document_id=document_id,
        tag_id=tag_id,
    )
    db.add(association)
    db.flush()
    return association


def remove_tag_from_document(
    db: Session,
    document_id: UUID,
    tag_id: UUID,
) -> None:
    statement = select(DocumentTag).where(
        DocumentTag.document_id == document_id,
        DocumentTag.tag_id == tag_id,
    )

    association = db.scalar(statement)

    if association is not None:
        db.delete(association)
        db.flush()


def get_document_tags(
    db: Session,
    document_id: UUID,
    org_id: UUID,
) -> list[Tag]:
    statement = (
        select(Tag)
        .join(DocumentTag, DocumentTag.tag_id == Tag.id)
        .where(
            DocumentTag.document_id == document_id,
            Tag.org_id == org_id,
        )
        .order_by(Tag.name)
    )

    return list(db.scalars(statement).all())
