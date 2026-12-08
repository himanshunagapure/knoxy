from uuid import UUID

from sqlalchemy import desc, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.document_search import DocumentSearchIndex
from app.models.documents import Document


def upsert_document_search_content(
    db: Session,
    org_id: UUID,
    document_id: UUID,
    version: int,
    title: str,
    content: str,
) -> None:
    """
    Insert or update extracted content for one document version.

    PostgreSQL automatically regenerates search_vector.
    """

    statement = insert(DocumentSearchIndex).values(
        org_id=org_id,
        document_id=document_id,
        version=version,
        title=title,
        content=content,
    )

    statement = statement.on_conflict_do_update(
        constraint="uq_document_search_document_version",
        set_={
            "org_id": org_id,
            "title": title,
            "content": content,
        },
    )

    db.execute(statement)


def update_document_search_title(
    db: Session,
    org_id: UUID,
    document_id: UUID,
    title: str,
) -> int:
    """
    Update the title in all indexed versions of a document.
    """

    result = db.execute(
        update(DocumentSearchIndex)
        .where(
            DocumentSearchIndex.org_id == org_id,
            DocumentSearchIndex.document_id == document_id,
        )
        .values(title=title)
    )

    return result.rowcount or 0


def search_documents(
    db: Session,
    org_id: UUID,
    query_text: str,
    limit: int,
    offset: int,
) -> tuple[list[dict], int]:
    """
    Search ready documents belonging to one organization.

    Only the current document version is returned.
    """

    ts_query = func.plainto_tsquery(
        "english",
        query_text,
    )

    matches = (
        DocumentSearchIndex.search_vector.op("@@")(ts_query)
    )

    rank = func.ts_rank_cd(
        DocumentSearchIndex.search_vector,
        ts_query,
    )

    snippet = func.ts_headline(
        "english",
        DocumentSearchIndex.content,
        ts_query,
        "MaxWords=35, MinWords=12, "
        "StartSel=<mark>, StopSel=</mark>",
    )

    conditions = [
        Document.org_id == org_id,
        DocumentSearchIndex.org_id == org_id,
        Document.status == "ready",
        Document.version == DocumentSearchIndex.version,
        matches,
    ]

    statement = (
        select(
            Document.id.label("document_id"),
            Document.title.label("title"),
            Document.file_type.label("file_type"),
            Document.version.label("version"),
            Document.created_at.label("created_at"),
            rank.label("rank"),
            snippet.label("snippet"),
        )
        .select_from(Document)
        .join(
            DocumentSearchIndex,
            (
                DocumentSearchIndex.document_id == Document.id
            )
            & (
                DocumentSearchIndex.org_id == Document.org_id
            ),
        )
        .where(*conditions)
        .order_by(
            desc(rank),
            desc(Document.created_at),
            desc(Document.id),
        )
        .limit(limit)
        .offset(offset)
    )

    rows = db.execute(statement).mappings().all()

    count_statement = (
        select(func.count(Document.id))
        .select_from(Document)
        .join(
            DocumentSearchIndex,
            (
                DocumentSearchIndex.document_id == Document.id
            )
            & (
                DocumentSearchIndex.org_id == Document.org_id
            ),
        )
        .where(*conditions)
    )

    total = db.scalar(count_statement) or 0

    items = [
        {
            "document_id": row["document_id"],
            "title": row["title"],
            "file_type": row["file_type"],
            "version": row["version"],
            "created_at": row["created_at"],
            "rank": float(row["rank"] or 0),
            "snippet": row["snippet"],
        }
        for row in rows
    ]

    return items, total