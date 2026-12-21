import re
from uuid import uuid4

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models.user import User
from app.repositories.organization_repository import (
    get_organization_by_slug,
    create_organization,
    get_user_organizations,
)
from app.repositories.membership_repository import (
    create_membership,
)


class OrganizationCreationError(Exception):
    pass


def generate_slug(name: str) -> str:
    """
    Convert organization name into a URL-friendly slug.

    Example:
        Acme Technologies -> acme-technologies
    """

    slug = name.lower().strip()

    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    slug = slug.strip("-")

    return slug or "organization"

# Transaction
# We create two records:
# 1. An organization.
# 2. A membership linking the creator to that organization.
# Both must succeed together.

def create_organization_for_user(
    db: Session,
    current_user: User,
    organization_name: str,
):
    try:
        # 1. Generate a base slug
        base_slug = generate_slug(organization_name)
        slug = base_slug

        # 2. Avoid collisions with existing organization slugs
        if get_organization_by_slug(db, slug):
            slug = f"{base_slug}-{uuid4().hex[:8]}"

        # 3. Create organization
        organization = create_organization(
            db=db,
            name=organization_name,
            slug=slug,
        )

        # 4. Make the creator the first admin
        create_membership(
            db=db,
            user_id=current_user.id,
            org_id=organization.id,
            role="admin",
        )

        # 5. Commit both database operations together
        db.commit()

        db.refresh(organization)

        return organization

    except IntegrityError as exc:
        db.rollback()

        raise OrganizationCreationError(
            "Could not create organization due to a database constraint."
        ) from exc

    except Exception:
        db.rollback()
        raise

def list_organizations_for_user(
    db: Session,
    current_user: User,
):
    return get_user_organizations(
        db=db,
        user_id=current_user.id,
    )