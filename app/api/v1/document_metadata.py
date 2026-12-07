
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.postgres import get_db
from app.api.dependencies import get_current_user
from app.models.user import User

from app.schemas.document_version import (
    DocumentVersionCreate,
    DocumentVersionResponse,
)
from app.schemas.tag import (
    TagCreate,
    TagResponse,
    AttachTagRequest,
)

from app.services.document_metadata_service import (
    create_version,
    list_versions,
    create_organization_tag,
    list_tags,
    attach_document_tag,
    list_document_tags,
    detach_document_tag,
    TagNotFound,
)

from app.services.document_service import DocumentNotFound

from app.services.authorization_service import (
    OrganizationAccessDenied,
    OrganizationPermissionDenied,
)


router = APIRouter()


def handle_metadata_error(exc: Exception):
    if isinstance(exc, (OrganizationAccessDenied, OrganizationPermissionDenied)):
        raise HTTPException(status_code=403, detail=str(exc))

    if isinstance(exc, (DocumentNotFound, TagNotFound)):
        raise HTTPException(status_code=404, detail=str(exc))


@router.post(
    "/orgs/{org_id}/documents/{document_id}/versions",
    response_model=DocumentVersionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_version_endpoint(
    org_id: UUID,
    document_id: UUID,
    payload: DocumentVersionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return create_version(
            db, org_id, document_id, current_user,
            payload.storage_path, payload.size_bytes,
        )
    except (OrganizationAccessDenied, OrganizationPermissionDenied,
            DocumentNotFound) as exc:
        handle_metadata_error(exc)


@router.get(
    "/orgs/{org_id}/documents/{document_id}/versions",
    response_model=list[DocumentVersionResponse],
)
def list_versions_endpoint(
    org_id: UUID,
    document_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return list_versions(
            db, org_id, document_id, current_user
        )
    except (OrganizationAccessDenied, OrganizationPermissionDenied,
            DocumentNotFound) as exc:
        handle_metadata_error(exc)


@router.post(
    "/orgs/{org_id}/tags",
    response_model=TagResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_tag_endpoint(
    org_id: UUID,
    payload: TagCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return create_organization_tag(
            db, org_id, current_user, payload.name
        )
    except (OrganizationAccessDenied, OrganizationPermissionDenied) as exc:
        handle_metadata_error(exc)


@router.get(
    "/orgs/{org_id}/tags",
    response_model=list[TagResponse],
)
def list_tags_endpoint(
    org_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return list_tags(db, org_id, current_user)
    except (OrganizationAccessDenied, OrganizationPermissionDenied) as exc:
        handle_metadata_error(exc)


@router.get(
    "/orgs/{org_id}/documents/{document_id}/tags",
    response_model=list[TagResponse],
)
def list_document_tags_endpoint(
    org_id: UUID,
    document_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return list_document_tags(
            db, org_id, document_id, current_user
        )
    except (OrganizationAccessDenied, OrganizationPermissionDenied,
            DocumentNotFound) as exc:
        handle_metadata_error(exc)


@router.post(
    "/orgs/{org_id}/documents/{document_id}/tags",
    status_code=status.HTTP_204_NO_CONTENT,
)
def attach_tag_endpoint(
    org_id: UUID,
    document_id: UUID,
    payload: AttachTagRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        attach_document_tag(
            db, org_id, document_id,
            payload.tag_id, current_user,
        )
    except (OrganizationAccessDenied, OrganizationPermissionDenied,
            DocumentNotFound, TagNotFound) as exc:
        handle_metadata_error(exc)


@router.delete(
    "/orgs/{org_id}/documents/{document_id}/tags/{tag_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def detach_tag_endpoint(
    org_id: UUID,
    document_id: UUID,
    tag_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        detach_document_tag(
            db, org_id, document_id, tag_id, current_user
        )
    except (OrganizationAccessDenied, OrganizationPermissionDenied,
            DocumentNotFound, TagNotFound) as exc:
        handle_metadata_error(exc)
