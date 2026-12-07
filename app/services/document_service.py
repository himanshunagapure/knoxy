# The service will:
# - Check the user's organization membership and role.
# - Call the repository functions.
# - Commit successful operations.
# - Roll back failed operations.
# - Return a not-found error when a document doesn't belong to the requested organization.

from pathlib import Path
from uuid import UUID

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.documents import Document

from app.services.authorization_service import (
    authorize_organization_action,
)

from app.repositories.document_repository import (
    create_document as repo_create_document,
    get_document as repo_get_document,
    get_organization_documents,
    update_document as repo_update_document,
    delete_document as repo_delete_document,
)

from app.repositories.document_version_repository import (
    get_next_version_number,
    create_document_version,
)

from app.repositories.audit_repository import create_audit_log

from app.core.storage import (
    save_uploaded_file,
    delete_stored_file,
    FileValidationError,
)

class DocumentNotFound(Exception):
    pass


def _get_document_or_raise(
    db: Session,
    document_id: UUID,
    org_id: UUID,
) -> Document:
    document = repo_get_document(
        db=db,
        document_id=document_id,
        org_id=org_id,
    )

    if document is None:
        raise DocumentNotFound("Document not found.")

    return document

async def upload_document(
    db: Session,
    org_id: UUID,
    current_user: User,
    upload_file: UploadFile,
    title: str | None = None,
) -> Document:

    authorize_organization_action(
        db,
        org_id,
        current_user,
        "documents:upload",
    )

    original_filename = upload_file.filename or ""
    extension = Path(original_filename).suffix.lower()

    allowed_extensions = {
        ".pdf": "pdf",
        ".docx": "docx",
        ".txt": "txt",
    }

    if extension not in allowed_extensions:
        raise FileValidationError(
            "Only PDF, DOCX and TXT files are allowed."
        )

    file_type = allowed_extensions[extension]

    document_title = (
        title.strip()
        if title and title.strip()
        else Path(original_filename).stem.strip()
    )

    if not document_title:
        raise FileValidationError(
            "Document title cannot be empty."
        )

    if len(document_title) > 255:
        raise FileValidationError(
            "Document title cannot exceed 255 characters."
        )

    storage_path = None

    try:
        # 1. Create document metadata.
        document = repo_create_document(
            db=db,
            org_id=org_id,
            title=document_title,
            file_type=file_type,
            created_by=current_user.id,
        )

        # Flush generates the document ID before commit.
        db.flush()

        # 2. Save the uploaded file.
        storage_path, size_bytes = await save_uploaded_file(
            upload_file=upload_file,
            org_id=org_id,
            document_id=document.id,
        )

        # 3. Create the first version record.
        version_number = get_next_version_number(
            db=db,
            document_id=document.id,
        )

        create_document_version(
            db=db,
            document_id=document.id,
            version=version_number,
            storage_path=storage_path,
            size_bytes=size_bytes,
            created_by=current_user.id,
        )

        # Document.version is currently the version count.
        document.version = version_number

        # 4. Create audit record in the same transaction.
        create_audit_log(
            db=db,
            org_id=org_id,
            user_id=current_user.id,
            action="document.uploaded",
            resource="document",
            resource_id=str(document.id),
            detail={
                "title": document.title,
                "file_type": document.file_type,
                "version": version_number,
                "size_bytes": size_bytes,
            },
        )

        # 5. Commit both database records together.
        db.commit()
        db.refresh(document)

        return document

    except Exception:
        # 6. Roll back database changes.
        db.rollback()

        # 6. Remove the stored file if the database transaction fails/ already saved.
        if storage_path is not None:
            try:
                delete_stored_file(storage_path)
            except OSError:
                # Do not hide the original database/storage error.
                pass

        raise


def create_document(
    db: Session,
    org_id: UUID,
    current_user: User,
    title: str,
    file_type: str,
    idempotency_key: str | None = None,
) -> Document:
    authorize_organization_action(
        db, org_id, current_user, "documents:upload"
    )

    try:
        document = repo_create_document(
            db=db,
            org_id=org_id,
            title=title,
            file_type=file_type,
            created_by=current_user.id,
            idempotency_key=idempotency_key,
        )

        create_audit_log(
            db=db,
            org_id=org_id,
            user_id=current_user.id,
            action="document.created",
            resource="document",
            resource_id=str(document.id),
            detail={
                "title": document.title,
                "file_type": document.file_type,
            },
        )

        db.commit()
        db.refresh(document)
        return document

    except Exception:
        db.rollback()
        raise


def list_documents(
    db: Session,
    org_id: UUID,
    current_user: User,
    limit: int = 20,
    offset: int = 0,
) -> list[Document]:
    authorize_organization_action(
        db, org_id, current_user, "documents:read"
    )

    return get_organization_documents(
        db=db,
        org_id=org_id,
        limit=limit,
        offset=offset,
    )


def get_document(
    db: Session,
    org_id: UUID,
    document_id: UUID,
    current_user: User,
) -> Document:
    authorize_organization_action(
        db, org_id, current_user, "documents:read"
    )

    return _get_document_or_raise(db, document_id, org_id)


def update_document(
    db: Session,
    org_id: UUID,
    document_id: UUID,
    current_user: User,
    title: str,
) -> Document:
    authorize_organization_action(
        db, org_id, current_user, "documents:edit"
    )

    try:
        document = _get_document_or_raise(
            db, document_id, org_id
        )

        old_title = document.title

        document = repo_update_document(
            db=db,
            document=document,
            title=title,
        )

        create_audit_log(
            db=db,
            org_id=org_id,
            user_id=current_user.id,
            action="document.updated",
            resource="document",
            resource_id=str(document.id),
            detail={
                "old_title": old_title,
                "new_title": document.title,
            },
        )

        db.commit()
        db.refresh(document)
        return document

    except Exception:
        db.rollback()
        raise


def delete_document(
    db: Session,
    org_id: UUID,
    document_id: UUID,
    current_user: User,
) -> None:
    authorize_organization_action(
        db, org_id, current_user, "documents:delete"
    )

    try:
        document = _get_document_or_raise(
            db, document_id, org_id
        )

        # Capture details before deleting the document.
        document_details = {
            "title": document.title,
            "file_type": document.file_type,
            "version": document.version,
        }

        create_audit_log(
            db=db,
            org_id=org_id,
            user_id=current_user.id,
            action="document.deleted",
            resource="document",
            resource_id=str(document.id),
            detail=document_details,
        )
        
        repo_delete_document(db, document)
        db.commit()

    except Exception:
        db.rollback()
        raise
