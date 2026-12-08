"""Add document full-text search index.

Revision ID: b8c4e21f9a10
Revises: a7b92c41d6e0
"""

from alembic import op
import sqlalchemy as sa

from sqlalchemy.dialects import postgresql


revision = "b8c4e21f9a10"

down_revision = "a7b92c41d6e0"

branch_labels = None

depends_on = None


def upgrade() -> None:

    op.create_table(
        "document_search",

        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),

        sa.Column(
            "org_id",
            sa.Uuid(),
            nullable=False,
        ),

        sa.Column(
            "document_id",
            sa.Uuid(),
            nullable=False,
        ),

        sa.Column(
            "version",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "title",
            sa.String(length=255),
            nullable=False,
        ),

        sa.Column(
            "content",
            sa.Text(),
            nullable=False,
        ),

        sa.Column(
            "search_vector",
            postgresql.TSVECTOR(),
            sa.Computed(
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
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),

        sa.ForeignKeyConstraint(
            ["org_id"],
            ["organizations.id"],
            ondelete="CASCADE",
        ),

        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            ondelete="CASCADE",
        ),

        sa.PrimaryKeyConstraint("id"),

        sa.UniqueConstraint(
            "document_id",
            "version",
            name="uq_document_search_document_version",
        ),
    )

    op.create_index(
        "idx_document_search_org_document_version",
        "document_search",
        ["org_id", "document_id", "version"],
        unique=False,
    )

    op.create_index(
        "idx_document_search_vector_gin",
        "document_search",
        ["search_vector"],
        unique=False,
        postgresql_using="gin",
    )


def downgrade() -> None:

    op.drop_index(
        "idx_document_search_vector_gin",
        table_name="document_search",
    )

    op.drop_index(
        "idx_document_search_org_document_version",
        table_name="document_search",
    )

    op.drop_table("document_search")