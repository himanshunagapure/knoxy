#This layer handles authorization and pagination logic.
import base64
import binascii
import json

from datetime import datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.user import User

from app.services.authorization_service import (
    authorize_organization_action,
)

from app.services.pipeline_status_service import add_pipeline_status

from app.repositories.document_listing_repository import (
    get_documents_page,
    get_documents_cursor_page,
)


class InvalidDocumentCursor(Exception):
    pass


def encode_cursor(document) -> str:
    cursor_data = {
        "created_at": document.created_at.isoformat(),
        "id": str(document.id),
    }

    json_data = json.dumps(
        cursor_data,
        separators=(",", ":"),
    ).encode("utf-8")

    return (
        base64.urlsafe_b64encode(json_data)
        .decode("utf-8")
        .rstrip("=")
    )


def decode_cursor(cursor: str) -> tuple[datetime, UUID]:
    try:
        # Restore Base64 padding.
        padded_cursor = cursor + "=" * (-len(cursor) % 4)

        decoded_data = base64.urlsafe_b64decode(
            padded_cursor.encode("utf-8")
        )

        cursor_data = json.loads(decoded_data.decode("utf-8"))

        created_at = datetime.fromisoformat(
            cursor_data["created_at"]
        )

        document_id = UUID(cursor_data["id"])

        if created_at.tzinfo is None:
            raise ValueError("Cursor timestamp must include timezone.")

        return created_at, document_id

    except (
        ValueError,
        KeyError,
        TypeError,
        binascii.Error,
        json.JSONDecodeError,
    ) as exc:
        raise InvalidDocumentCursor(
            "Invalid or malformed pagination cursor."
        ) from exc


def list_documents_page(
    db: Session,
    org_id: UUID,
    current_user: User,
    limit: int = 20,
    offset: int = 0,
    status: str | None = None,
    file_type: str | None = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
) -> dict:

    authorize_organization_action(
        db,
        org_id,
        current_user,
        "documents:read",
    )

    documents, total = get_documents_page(
        db=db,
        org_id=org_id,
        limit=limit,
        offset=offset,
        status=status,
        file_type=file_type,
        sort_by=sort_by,
        sort_order=sort_order,
    )

    return {
        "items": add_pipeline_status(org_id, documents),
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_next": offset + len(documents) < total,
    }


def list_documents_cursor(
    db: Session,
    org_id: UUID,
    current_user: User,
    limit: int = 20,
    cursor: str | None = None,
    status: str | None = None,
    file_type: str | None = None,
) -> dict:

    authorize_organization_action(
        db,
        org_id,
        current_user,
        "documents:read",
    )

    cursor_created_at = None
    cursor_id = None

    if cursor:
        cursor_created_at, cursor_id = decode_cursor(cursor)

    documents = get_documents_cursor_page(
        db=db,
        org_id=org_id,
        limit=limit,
        cursor_created_at=cursor_created_at,
        cursor_id=cursor_id,
        status=status,
        file_type=file_type,
    )

    has_more = len(documents) > limit

    # Remove the extra record used to determine whether another page exists.
    documents = documents[:limit]

    next_cursor = None

    if has_more and documents:
        next_cursor = encode_cursor(documents[-1])

    return {
        "items": add_pipeline_status(org_id, documents),
        "next_cursor": next_cursor,
        "has_more": has_more,
    }