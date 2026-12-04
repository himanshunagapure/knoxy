from sqlalchemy.orm import Session

from app.models.membership import Membership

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