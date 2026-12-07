
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    UploadFile,
    File,
    Form,
    status,
)
from sqlalchemy.orm import Session

from app.core.postgres import get_db
from app.api.dependencies import get_current_user

from app.models.user import User

from app.schemas.document import (
    DocumentUpdate,
    DocumentResponse,
)

from app.services.document_service import (
    upload_document,
    list_documents,
    get_document,
    update_document,
    delete_document,
    DocumentNotFound,
)

from app.services.authorization_service import (
    OrganizationAccessDenied,
    OrganizationPermissionDenied,
)

from app.core.storage import FileValidationError

router = APIRouter()


def handle_authorization_error(error: Exception):
    if isinstance(error, OrganizationAccessDenied):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        )

    if isinstance(error, OrganizationPermissionDenied):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        )


@router.post(
    "/orgs/{org_id}/documents",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document_endpoint(
    org_id: UUID,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return await upload_document(
            db=db,
            org_id=org_id,
            current_user=current_user,
            upload_file=file,
            title=title,
        )

    except FileValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    except (OrganizationAccessDenied, OrganizationPermissionDenied) as exc:
        handle_authorization_error(exc)


# def create_document_endpoint(
#     org_id: UUID,
#     payload: DocumentCreate,
#     db: Session = Depends(get_db),
#     current_user: User = Depends(get_current_user),
# ):
#     try:
#         return create_document(
#             db=db,
#             org_id=org_id,
#             current_user=current_user,
#             title=payload.title,
#             file_type=payload.file_type,
#             idempotency_key=payload.idempotency_key,
#         )

#     except (OrganizationAccessDenied, OrganizationPermissionDenied) as exc:
#         handle_authorization_error(exc)


@router.get(
    "/orgs/{org_id}/documents",
    response_model=list[DocumentResponse],
)
def list_documents_endpoint(
    org_id: UUID,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return list_documents(
            db=db,
            org_id=org_id,
            current_user=current_user,
            limit=limit,
            offset=offset,
        )

    except (OrganizationAccessDenied, OrganizationPermissionDenied) as exc:
        handle_authorization_error(exc)


@router.get(
    "/orgs/{org_id}/documents/{document_id}",
    response_model=DocumentResponse,
)
def get_document_endpoint(
    org_id: UUID,
    document_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return get_document(
            db=db,
            org_id=org_id,
            document_id=document_id,
            current_user=current_user,
        )

    except DocumentNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    except (OrganizationAccessDenied, OrganizationPermissionDenied) as exc:
        handle_authorization_error(exc)


@router.patch(
    "/orgs/{org_id}/documents/{document_id}",
    response_model=DocumentResponse,
)
def update_document_endpoint(
    org_id: UUID,
    document_id: UUID,
    payload: DocumentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return update_document(
            db=db,
            org_id=org_id,
            document_id=document_id,
            current_user=current_user,
            title=payload.title,
        )

    except DocumentNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    except (OrganizationAccessDenied, OrganizationPermissionDenied) as exc:
        handle_authorization_error(exc)


@router.delete(
    "/orgs/{org_id}/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_document_endpoint(
    org_id: UUID,
    document_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        delete_document(
            db=db,
            org_id=org_id,
            document_id=document_id,
            current_user=current_user,
        )

    except DocumentNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    except (OrganizationAccessDenied, OrganizationPermissionDenied) as exc:
        handle_authorization_error(exc)
