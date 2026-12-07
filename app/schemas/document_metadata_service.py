
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.user import User
from app.models.document_version import DocumentVersion
from app.models.tag import Tag

from app.services.authorization_service import (
    authorize_organization_action,
)

from app.services.document_service import (
    _get_document_or_raise,
    DocumentNotFound,
)

from app.repositories.document_version_repository import (
    get_document_for_update,
    get_next_version_number,
    create_document_version as repo_create_version,
    list_document_versions as repo_list_versions,
)

from app.repositories.tag_repository import (
    create_tag as repo_create_tag,
    get_tag as repo_get_tag,
    list_organization_tags,
    attach_tag_to_document,
    remove_tag_from_document,
    get_document_tags,
)


class TagNotFound(Exception):
    pass


def create_version(
    db: Session,
    org_id: UUID,
    document_id: UUID,
    current_user: User,
    storage_path: str,
    size_bytes: int,
) -> DocumentVersion:
    authorize_organization_action(
        db, org_id, current_user, "documents:upload"
    )

    try:
        document = get_document_for_update(
            db, document_id, org_id
        )

        if document is None:
            raise DocumentNotFound("Document not found.")

        next_version = get_next_version_number(
            db, document_id
        )

        version = repo_create_version(
            db=db,
            document_id=document_id,
            version=next_version,
            storage_path=storage_path,
            size_bytes=size_bytes,
            created_by=current_user.id,
        )

        document.version = next_version

        db.commit()
        db.refresh(version)
        return version

    except Exception:
        db.rollback()
        raise


def list_versions(
    db: Session,
    org_id: UUID,
    document_id: UUID,
    current_user: User,
) -> list[DocumentVersion]:
    authorize_organization_action(
        db, org_id, current_user, "documents:read"
    )

    _get_document_or_raise(db, document_id, org_id)

    return repo_list_versions(db, document_id)


def create_organization_tag(
    db: Session,
    org_id: UUID,
    current_user: User,
    name: str,
) -> Tag:
    authorize_organization_action(
        db, org_id, current_user, "documents:edit"
    )

    try:
        tag = repo_create_tag(
            db=db,
            org_id=org_id,
            name=name.strip(),
        )
        db.commit()
        db.refresh(tag)
        return tag

    except Exception:
        db.rollback()
        raise


def list_tags(
    db: Session,
    org_id: UUID,
    current_user: User,
) -> list[Tag]:
    authorize_organization_action(
        db, org_id, current_user, "documents:read"
    )

    return list_organization_tags(db, org_id)


def attach_document_tag(
    db: Session,
    org_id: UUID,
    document_id: UUID,
    tag_id: UUID,
    current_user: User,
) -> None:
    authorize_organization_action(
        db, org_id, current_user, "documents:edit"
    )

    try:
        _get_document_or_raise(db, document_id, org_id)

        tag = repo_get_tag(db, tag_id, org_id)

        if tag is None:
            raise TagNotFound("Tag not found in this organization.")

        attach_tag_to_document(
            db, document_id, tag_id
        )

        db.commit()

    except Exception:
        db.rollback()
        raise


def list_document_tags(
    db: Session,
    org_id: UUID,
    document_id: UUID,
    current_user: User,
) -> list[Tag]:
    authorize_organization_action(
        db, org_id, current_user, "documents:read"
    )

    _get_document_or_raise(db, document_id, org_id)

    return get_document_tags(db, document_id, org_id)


def detach_document_tag(
    db: Session,
    org_id: UUID,
    document_id: UUID,
    tag_id: UUID,
    current_user: User,
) -> None:
    authorize_organization_action(
        db, org_id, current_user, "documents:edit"
    )

    try:
        _get_document_or_raise(db, document_id, org_id)

        tag = repo_get_tag(db, tag_id, org_id)

        if tag is None:
            raise TagNotFound("Tag not found in this organization.")

        remove_tag_from_document(
            db, document_id, tag_id
        )

        db.commit()

    except Exception:
        db.rollback()
        raise
