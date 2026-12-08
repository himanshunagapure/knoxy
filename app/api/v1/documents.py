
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
    Header,
    Response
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
    upload_document_idempotently,
)
from app.core.idempotency import (
    IdempotencyInProgress,
    IdempotencyCacheError,
)
from app.services.authorization_service import (
    OrganizationAccessDenied,
    OrganizationPermissionDenied,
)
from typing import Literal

from app.schemas.document_listing import (
    DocumentListResponse,
    DocumentCursorListResponse,
    DocumentStatus,
    DocumentFileType,
)

from app.services.document_listing_service import (
    list_documents_page,
    list_documents_cursor,
    InvalidDocumentCursor,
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
    response: Response,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    idempotency_key: str = Header(
        ...,
        alias="Idempotency-Key",
        min_length=1,
        max_length=255,
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        document, created = await upload_document_idempotently(
            db=db,
            org_id=org_id,
            current_user=current_user,
            upload_file=file,
            title=title,
            idempotency_key=idempotency_key,
        )

        if not created:
            response.status_code = status.HTTP_200_OK

        return document

    except IdempotencyInProgress as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )

    except IdempotencyCacheError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )

    except FileValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    except (
        OrganizationAccessDenied,
        OrganizationPermissionDenied,
    ) as exc:
        handle_authorization_error(exc)

# async def upload_document_endpoint(
#     org_id: UUID,
#     file: UploadFile = File(...),
#     title: str | None = Form(default=None),
#     db: Session = Depends(get_db),
#     current_user: User = Depends(get_current_user),
# ):
#     try:
#         return await upload_document(
#             db=db,
#             org_id=org_id,
#             current_user=current_user,
#             upload_file=file,
#             title=title,
#         )

#     except FileValidationError as exc:
#         raise HTTPException(
#             status_code=status.HTTP_400_BAD_REQUEST,
#             detail=str(exc),
#         )

#     except (OrganizationAccessDenied, OrganizationPermissionDenied) as exc:
#         handle_authorization_error(exc)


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
    "/orgs/{org_id}/documents/cursor",
    response_model=DocumentCursorListResponse,
)
def list_documents_cursor_endpoint(
    org_id: UUID,

    limit: int = Query(default=20, ge=1, le=100),
    cursor: str | None = Query(default=None),

    status: DocumentStatus | None = Query(default=None),
    file_type: DocumentFileType | None = Query(default=None),

    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return list_documents_cursor(
            db=db,
            org_id=org_id,
            current_user=current_user,
            limit=limit,
            cursor=cursor,
            status=status,
            file_type=file_type,
        )

    except InvalidDocumentCursor as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except (
        OrganizationAccessDenied,
        OrganizationPermissionDenied,
    ) as exc:
        handle_authorization_error(exc)

@router.get(
    "/orgs/{org_id}/documents",
    response_model=DocumentListResponse,
)
def list_documents_endpoint(
    org_id: UUID,

    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),

    status: DocumentStatus | None = Query(default=None),
    file_type: DocumentFileType | None = Query(default=None),

    sort_by: Literal[
        "created_at",
        "title",
        "status",
        "file_type",
        "version",
    ] = Query(default="created_at"),

    sort_order: Literal["asc", "desc"] = Query(default="desc"),

    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return list_documents_page(
            db=db,
            org_id=org_id,
            current_user=current_user,
            limit=limit,
            offset=offset,
            status=status,
            file_type=file_type,
            sort_by=sort_by,
            sort_order=sort_order,
        )

    except (
        OrganizationAccessDenied,
        OrganizationPermissionDenied,
    ) as exc:
        handle_authorization_error(exc)

# def list_documents_endpoint(
#     org_id: UUID,
#     limit: int = Query(default=20, ge=1, le=100),
#     offset: int = Query(default=0, ge=0),
#     db: Session = Depends(get_db),
#     current_user: User = Depends(get_current_user),
# ):
#     try:
#         return list_documents(
#             db=db,
#             org_id=org_id,
#             current_user=current_user,
#             limit=limit,
#             offset=offset,
#         )

#     except (OrganizationAccessDenied, OrganizationPermissionDenied) as exc:
#         handle_authorization_error(exc)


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
