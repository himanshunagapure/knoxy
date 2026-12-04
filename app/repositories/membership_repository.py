from sqlalchemy.orm import Session
from sqlalchemy import select, func

from app.models.membership import Membership
from app.models.user import User

#This function creates the relationship between a user and an organization.
# For the creator, we'll always pass: role = "admin" . The role is decided by the backend, not the client.
def create_membership(
    db: Session,
    user_id,
    org_id,
    role: str,
):
    membership = Membership(
        user_id=user_id,
        org_id=org_id,
        role=role,
    )

    db.add(membership)
    db.flush()

    return membership

def get_membership(
    db: Session,
    user_id,
    org_id,
):
    statement = select(Membership).where(
        Membership.user_id == user_id,
        Membership.org_id == org_id,
    )

    return db.scalar(statement)


def get_organization_members(
    db: Session,
    org_id,
):
    statement = (
        select(Membership, User)
        .join(User, User.id == Membership.user_id)
        .where(Membership.org_id == org_id)
        .order_by(User.email)
    )

    return db.execute(statement).all()


def count_organization_admins(
    db: Session,
    org_id,
) -> int:
    statement = select(func.count()).select_from(Membership).where(
        Membership.org_id == org_id,
        Membership.role == "admin",
    )

    return db.scalar(statement) or 0


def update_membership_role(
    db: Session,
    membership: Membership,
    role: str,
):
    membership.role = role
    db.flush()

    return membership


def delete_membership(
    db: Session,
    membership: Membership,
):
    db.delete(membership)
    db.flush()