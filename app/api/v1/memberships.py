from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Response
from sqlalchemy.orm import Session

from app.core.postgres import get_db
from app.api.dependencies import get_current_user
from app.models.user import User
from app.repositories.user_repository import get_user_by_id

from app.schemas.membership import (
    MembershipCreate,
    MembershipRoleUpdate,
    MembershipResponse,
)

from app.services.membership_service import (
    add_organization_member,
    list_organization_members,
    change_member_role,
    remove_organization_member,
    OrganizationNotFound,
    UserNotFound,
    MembershipNotFound,
    AlreadyMember,
    PermissionDenied,
    LastAdminError,
)


router = APIRouter(
    prefix="/orgs/{org_id}/members",
    tags=["Organization Memberships"],
)


def handle_membership_error(exc):
    if isinstance(exc, OrganizationNotFound):
        code = status.HTTP_404_NOT_FOUND
    elif isinstance(exc, UserNotFound):
        code = status.HTTP_404_NOT_FOUND
    elif isinstance(exc, MembershipNotFound):
        code = status.HTTP_404_NOT_FOUND
    elif isinstance(exc, AlreadyMember):
        code = status.HTTP_409_CONFLICT
    elif isinstance(exc, PermissionDenied):
        code = status.HTTP_403_FORBIDDEN
    elif isinstance(exc, LastAdminError):
        code = status.HTTP_409_CONFLICT
    else:
        code = status.HTTP_500_INTERNAL_SERVER_ERROR

    raise HTTPException(
        status_code=code,
        detail=str(exc),
    )


@router.post(
    "",
    response_model=MembershipResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_member(
    org_id: UUID,
    request: MembershipCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        user, membership = add_organization_member(
            db=db,
            org_id=org_id,
            current_user=current_user,
            email=str(request.email),
            role=request.role,
        )

        return MembershipResponse(
            user_id=user.id,
            email=user.email,
            role=membership.role,
        )

    except Exception as exc:
        handle_membership_error(exc)


@router.get(
    "",
    response_model=list[MembershipResponse],
)
def get_members(
    org_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        rows = list_organization_members(
            db=db,
            org_id=org_id,
            current_user=current_user,
        )

        return [
            MembershipResponse(
                user_id=membership.user_id,
                email=user.email,
                role=membership.role,
            )
            for membership, user in rows
        ]

    except Exception as exc:
        handle_membership_error(exc)


@router.patch(
    "/{user_id}",
    response_model=MembershipResponse,
)
def update_member_role(
    org_id: UUID,
    user_id: UUID,
    request: MembershipRoleUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        membership = change_member_role(
            db=db,
            org_id=org_id,
            target_user_id=user_id,
            current_user=current_user,
            new_role=request.role,
        )

        # The target user is known by ID; load their email for the response.

        target_user = get_user_by_id(db, user_id)

        return MembershipResponse(
            user_id=membership.user_id,
            email=target_user.email,
            role=membership.role,
        )

    except Exception as exc:
        handle_membership_error(exc)


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_member(
    org_id: UUID,
    user_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        remove_organization_member(
            db=db,
            org_id=org_id,
            target_user_id=user_id,
            current_user=current_user,
        )

        return Response(status_code=status.HTTP_204_NO_CONTENT)

    except Exception as exc:
        handle_membership_error(exc)