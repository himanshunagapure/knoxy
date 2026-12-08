from uuid import UUID

from sqlalchemy import (
    and_,
    asc,
    desc,
    func,
    or_,
    select,
)
from sqlalchemy.orm import Session

from app.models.documents import Document


def _build_filters(
    org_id: UUID,
    status: str | None = None,
    file_type: str | None = None,
):
    conditions = [Document.org_id == org_id]

    if status is not None:
        conditions.append(Document.status == status)

    if file_type is not None:
        conditions.append(Document.file_type == file_type)

    return conditions


def get_documents_page(
    db: Session,
    org_id: UUID,
    limit: int,
    offset: int,
    status: str | None = None,
    file_type: str | None = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
) -> tuple[list[Document], int]:

    conditions = _build_filters(
        org_id=org_id,
        status=status,
        file_type=file_type,
    )

    # Only allow explicitly approved sort columns.
    sort_columns = {
        "created_at": Document.created_at,
        "title": Document.title,
        "status": Document.status,
        "file_type": Document.file_type,
        "version": Document.version,
    }

    sort_column = sort_columns[sort_by]

    if sort_order == "asc":
        primary_sort = asc(sort_column)
        tie_breaker = asc(Document.id)
    else:
        primary_sort = desc(sort_column)
        tie_breaker = desc(Document.id)

    # Fetch the requested page.
    statement = (
        select(Document)
        .where(*conditions)
        .order_by(primary_sort, tie_breaker)
        .limit(limit)
        .offset(offset)
    )

    documents = list(db.scalars(statement).all())

    # Count matching documents for pagination metadata.
    count_statement = (
        select(func.count(Document.id))
        .where(*conditions)
    )

    total = db.scalar(count_statement) or 0

    return documents, total


def get_documents_cursor_page(
    db: Session,
    org_id: UUID,
    limit: int,
    cursor_created_at=None,
    cursor_id: UUID | None = None,
    status: str | None = None,
    file_type: str | None = None,
) -> list[Document]:

    conditions = _build_filters(
        org_id=org_id,
        status=status,
        file_type=file_type,
    )

    # Continue after the last document from the previous page.
    if cursor_created_at is not None and cursor_id is not None:
        conditions.append(
            or_(
                Document.created_at < cursor_created_at,
                and_(
                    Document.created_at == cursor_created_at,
                    Document.id < cursor_id,
                ),
            )
        )

    statement = (
        select(Document)
        .where(*conditions)
        .order_by(
            desc(Document.created_at),
            desc(Document.id),
        )
        .limit(limit + 1)
    )

    return list(db.scalars(statement).all())