from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)

from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.postgres import get_db

from app.models.user import User

from app.schemas.search import SearchResponse

from app.services.authorization_service import (
    OrganizationAccessDenied,
    OrganizationPermissionDenied,
)

from app.services.search_service import (
    search_organization_documents,
)


router = APIRouter()


@router.get(
    "/orgs/{org_id}/search",
    response_model=SearchResponse,
    summary="Search organization documents",
)
def search_documents_endpoint(
    org_id: UUID,

    q: str = Query(
        ...,
        min_length=2,
        max_length=200,
        description="Text to search for",
    ),

    limit: int = Query(
        default=20,
        ge=1,
        le=100,
    ),

    offset: int = Query(
        default=0,
        ge=0,
        le=100000,
    ),

    db: Session = Depends(get_db),

    current_user: User = Depends(get_current_user),
):
    try:
        return search_organization_documents(
            db=db,
            org_id=org_id,
            current_user=current_user,
            query=q,
            limit=limit,
            offset=offset,
        )

    except OrganizationAccessDenied as exc:
        raise HTTPException(
            status_code=403,
            detail=str(exc),
        )

    except OrganizationPermissionDenied as exc:
        raise HTTPException(
            status_code=403,
            detail=str(exc),
        )