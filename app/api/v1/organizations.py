from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.postgres import get_db
from app.api.dependencies import get_current_user
from app.models.user import User
from app.schemas.organization import (
    OrganizationCreate,
    OrganizationResponse,
    OrganizationListResponse,
)
from app.services.organization_service import (
    create_organization_for_user,
    list_organizations_for_user,
    OrganizationCreationError,
)


router = APIRouter(
    prefix="/orgs",
    tags=["Organizations"],
)

# This endpoint uses get_current_user, so only users with valid access tokens can create organizations.
@router.post(
    "",
    response_model=OrganizationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_organization_endpoint(
    request: OrganizationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        organization = create_organization_for_user(
            db=db,
            current_user=current_user,
            organization_name=request.name,
        )

        return organization

    except OrganizationCreationError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )

@router.get(
    "",
    response_model=list[OrganizationListResponse],
)
def list_organizations_endpoint(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    organizations = list_organizations_for_user(
        db=db,
        current_user=current_user,
    )

    return [
        {
            "id": organization.id,
            "name": organization.name,
            "slug": organization.slug,
            "created_at": organization.created_at,
            "role": role,
        }
        for organization, role in organizations
    ]