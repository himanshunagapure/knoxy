# This table stores the extracted text for each document version
# PostgreSQL automatically generates a tsvector from the title and content.
import uuid

from sqlalchemy import (
    Computed,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class DocumentSearchIndex(Base):
    __tablename__ = "document_search"

    __table_args__ = (
        UniqueConstraint(
            "document_id",
            "version",
            name="uq_document_search_document_version",
        ),
        Index(
            "idx_document_search_org_document_version",
            "org_id",
            "document_id",
            "version",
        ),
        Index(
            "idx_document_search_vector_gin",
            "search_vector",
            postgresql_using="gin",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    org_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
    )

    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    search_vector: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed(
            """
            setweight(
                to_tsvector('english', coalesce(title, '')),
                'A'
            )
            ||
            setweight(
                to_tsvector('english', coalesce(content, '')),
                'B'
            )
            """,
            persisted=True,
        ),
        nullable=False,
    )

    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )