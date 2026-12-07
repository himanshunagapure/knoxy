# RBAC controls what a user can do. 
# Tenant isolation controls which organization's data a user can access.

from uuid import UUID

from sqlalchemy.orm import Session

from app.models.user import User
from app.models.membership import Membership

from app.repositories.membership_repository import get_membership

# Define which roles can perform which actions.
ROLE_PERMISSIONS = {
    "admin": {
        "documents:read",
        "documents:search",
        "documents:upload",
        "documents:edit",
        "documents:delete",
        "members:manage",
        "audit:read",
        "organization:manage",
    },

    "editor": {
        "documents:read",
        "documents:search",
        "documents:upload",
        "documents:edit",
    },

    "viewer": {
        "documents:read",
        "documents:search",
    },
}


class OrganizationAccessDenied(Exception):
    pass


class OrganizationPermissionDenied(Exception):
    pass


def authorize_organization_action(
    db: Session,
    org_id: UUID,
    current_user: User,
    permission: str,
) -> Membership:

    # 1. Check whether the user belongs to this organization.
    membership = get_membership(
        db=db,
        user_id=current_user.id,
        org_id=org_id,
    )

    if membership is None:
        raise OrganizationAccessDenied(
            "You are not a member of this organization."
        )

    # 2. Check whether the permission exists.
    if permission not in {
        permission
        for permissions in ROLE_PERMISSIONS.values()
        for permission in permissions
    }:
        raise ValueError(f"Unknown permission: {permission}")

    # 3. Get the user's role in this organization.
    user_role = membership.role

    # 4. Check whether that role has the requested permission.
    allowed_permissions = ROLE_PERMISSIONS.get(user_role, set())

    if permission not in allowed_permissions:
        raise OrganizationPermissionDenied(
            "You do not have permission to perform this action."
        )

    # 5. Return membership when authorized.
    return membership