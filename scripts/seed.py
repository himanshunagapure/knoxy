
from sqlalchemy import select

from app.core.postgres import SessionLocal
from app.models import (
    Organization,
    User,
    Membership,
    Document,
    DocumentVersion,
)


# Demo organization and user
DEMO_ORG_SLUG = "knoxy-demo"
DEMO_USER_EMAIL = "admin@knoxy.local"

# Demo document
DEMO_DOCUMENT_TITLE = "Welcome to Knoxy"
DEMO_DOCUMENT_IDEMPOTENCY_KEY = "knoxy-demo-welcome-v1"
DEMO_STORAGE_PATH = "uploads/seed/knoxy-welcome-v1.txt"

# Sample text used to represent the demo file's metadata.
SAMPLE_DOCUMENT_CONTENT = """
Welcome to Knoxy!

Knoxy is an enterprise knowledge management application.

It allows organizations to upload documents, process their content,
and search for relevant information.

This is a sample document created by the Knoxy database seed script.
"""


def seed_database():
    with SessionLocal.begin() as db:

        # 1. Create or retrieve the demo organization
        organization = db.scalar(
            select(Organization).where(
                Organization.slug == DEMO_ORG_SLUG
            )
        )

        if organization is None:
            organization = Organization(
                slug=DEMO_ORG_SLUG,
                name="Knoxy Demo Organization",
            )
            db.add(organization)
            db.flush()

        # 2. Create or retrieve the demo user
        user = db.scalar(
            select(User).where(
                User.email == DEMO_USER_EMAIL
            )
        )

        if user is None:
            user = User(
                email=DEMO_USER_EMAIL,
                hashed_password=None,
            )
            db.add(user)
            db.flush()

        # 3. Create admin membership if it doesn't exist
        membership = db.get(
            Membership,
            {
                "user_id": user.id,
                "org_id": organization.id,
            },
        )

        if membership is None:
            membership = Membership(
                user_id=user.id,
                org_id=organization.id,
                role="admin",
            )
            db.add(membership)

        # 4. Create or retrieve the demo document
        document = db.scalar(
            select(Document).where(
                Document.org_id == organization.id,
                Document.idempotency_key
                == DEMO_DOCUMENT_IDEMPOTENCY_KEY,
            )
        )

        if document is None:
            document = Document(
                org_id=organization.id,
                title=DEMO_DOCUMENT_TITLE,
                file_type="txt",
                status="pending",
                idempotency_key=DEMO_DOCUMENT_IDEMPOTENCY_KEY,
                created_by=user.id,
                version=1,
            )
            db.add(document)
            db.flush()

        # 5. Create the first document version if it doesn't exist
        document_version = db.scalar(
            select(DocumentVersion).where(
                DocumentVersion.document_id == document.id,
                DocumentVersion.version == 1,
            )
        )

        if document_version is None:
            document_version = DocumentVersion(
                document_id=document.id,
                version=1,
                storage_path=DEMO_STORAGE_PATH,
                size_bytes=len(
                    SAMPLE_DOCUMENT_CONTENT.encode("utf-8")
                ),
                created_by=user.id,
            )
            db.add(document_version)

        # Save IDs before leaving the transaction
        organization_id = organization.id
        user_id = user.id
        document_id = document.id

    print("Seed completed successfully!")
    print("--------------------------------")
    print(f"Organization ID: {organization_id}")
    print(f"User ID: {user_id}")
    print(f"User Email: {DEMO_USER_EMAIL}")
    print(f"Document ID: {document_id}")
    print(f"Document Title: {DEMO_DOCUMENT_TITLE}")
    print("Document Version: 1")
    print(f"Storage Path: {DEMO_STORAGE_PATH}")


if __name__ == "__main__":
    seed_database()
