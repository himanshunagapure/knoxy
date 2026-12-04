from uuid import UUID

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models.user import User

from app.repositories.user_repository import get_user_by_email

from app.repositories.organization_repository import (
    get_organization_by_id,
)

from app.repositories.membership_repository import (
    get_membership,
    create_membership,
    get_organization_members,
    count_organization_admins,
    update_membership_role,
    delete_membership,
)


class MembershipError(Exception):
    pass


class OrganizationNotFound(MembershipError):
    pass


class UserNotFound(MembershipError):
    pass


class MembershipNotFound(MembershipError):
    pass


class AlreadyMember(MembershipError):
    pass


class PermissionDenied(MembershipError):
    pass


class LastAdminError(MembershipError):
    pass


def _get_organization_or_raise(db: Session, org_id: UUID):
    organization = get_organization_by_id(db, org_id)

    if organization is None:
        raise OrganizationNotFound("Organization not found.")

    return organization


def _require_admin(
    db: Session,
    org_id: UUID,
    current_user: User,
):
    membership = get_membership(
        db,
        user_id=current_user.id,
        org_id=org_id,
    )

    if membership is None or membership.role != "admin":
        raise PermissionDenied(
            "Only organization admins can manage memberships."
        )

    return membership


def _require_member(
    db: Session,
    org_id: UUID,
    current_user: User,
):
    membership = get_membership(
        db,
        user_id=current_user.id,
        org_id=org_id,
    )

    if membership is None:
        raise PermissionDenied(
            "You are not a member of this organization."
        )

    return membership


def add_organization_member(
    db: Session,
    org_id: UUID,
    current_user: User,
    email: str,
    role: str,
):
    try:
        _get_organization_or_raise(db, org_id)

        # Only an admin can add members.
        _require_admin(db, org_id, current_user)

        # Find an existing registered user.
        user = get_user_by_email(db, email.lower())

        if user is None:
            raise UserNotFound(
                "No registered user exists with this email."
            )

        # Prevent duplicate membership.
        existing_membership = get_membership(
            db,
            user_id=user.id,
            org_id=org_id,
        )

        if existing_membership is not None:
            raise AlreadyMember(
                "This user is already a member of the organization."
            )

        membership = create_membership(
            db=db,
            user_id=user.id,
            org_id=org_id,
            role=role,
        )

        db.commit()

        return user, membership

    except IntegrityError as exc:
        db.rollback()

        raise AlreadyMember(
            "This user is already a member of the organization."
        ) from exc

    except Exception:
        db.rollback()
        raise


def list_organization_members(
    db: Session,
    org_id: UUID,
    current_user: User,
):
    _get_organization_or_raise(db, org_id)

    # Any member can view the organization's member list.
    _require_member(db, org_id, current_user)

    return get_organization_members(db, org_id)


def change_member_role(
    db: Session,
    org_id: UUID,
    target_user_id: UUID,
    current_user: User,
    new_role: str,
):
    try:
        _get_organization_or_raise(db, org_id)

        _require_admin(db, org_id, current_user)

        membership = get_membership(
            db,
            user_id=target_user_id,
            org_id=org_id,
        )

        if membership is None:
            raise MembershipNotFound(
                "Membership not found in this organization."
            )

        # Protect the last admin.
        if membership.role == "admin" and new_role != "admin":
            admin_count = count_organization_admins(db, org_id)

            if admin_count <= 1:
                raise LastAdminError(
                    "Cannot demote the last administrator."
                )

        update_membership_role(
            db,
            membership,
            new_role,
        )

        db.commit()

        return membership

    except IntegrityError:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise


def remove_organization_member(
    db: Session,
    org_id: UUID,
    target_user_id: UUID,
    current_user: User,
):
    try:
        _get_organization_or_raise(db, org_id)

        _require_admin(db, org_id, current_user)

        membership = get_membership(
            db,
            user_id=target_user_id,
            org_id=org_id,
        )

        if membership is None:
            raise MembershipNotFound(
                "Membership not found in this organization."
            )

        # Protect the last admin.
        if membership.role == "admin":
            admin_count = count_organization_admins(db, org_id)

            if admin_count <= 1:
                raise LastAdminError(
                    "Cannot remove the last administrator."
                )

        delete_membership(db, membership)

        db.commit()

    except Exception:
        db.rollback()
        raise