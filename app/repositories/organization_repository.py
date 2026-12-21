# The repository handles database operations. 
# It does not decide who becomes an admin or commit the overall business transaction.
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.organization import Organization
from app.models.membership import Membership

def get_organization_by_slug(db: Session, slug: str):
    statement = select(Organization).where(
        Organization.slug == slug
    )

    return db.scalar(statement)

def get_organization_by_id(
    db: Session,
    org_id,
):
    statement = select(Organization).where(
        Organization.id == org_id
    )

    return db.scalar(statement)

def create_organization(
    db: Session,
    name: str,
    slug: str,
):
    organization = Organization(
        name=name,
        slug=slug,
    )

    db.add(organization)

    # Executes INSERT and populates generated fields such as id.
    # Does not commit the transaction.
    db.flush()

    return organization

def get_user_organizations(
    db: Session,
    user_id,
):
    statement = (
        select(Organization, Membership.role)
        .join(
            Membership,
            Membership.org_id == Organization.id,
        )
        .where(
            Membership.user_id == user_id
        )
        .order_by(Organization.created_at.desc())
    )

    return db.execute(statement).all()