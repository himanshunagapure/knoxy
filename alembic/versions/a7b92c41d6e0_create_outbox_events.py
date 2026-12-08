"""create outbox events table

Revision ID: a7b92c41d6e0
Revises: c93df02a0346
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "a7b92c41d6e0"
down_revision: Union[str, Sequence[str], None] = "c93df02a0346"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "outbox_events",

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
            "aggregate_type",
            sa.String(length=100),
            nullable=False,
        ),

        sa.Column(
            "aggregate_id",
            sa.Uuid(),
            nullable=False,
        ),

        sa.Column(
            "event_type",
            sa.String(length=150),
            nullable=False,
        ),

        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),

        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),

        sa.Column(
            "attempts",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),

        sa.Column(
            "available_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),

        sa.Column(
            "locked_until",
            sa.DateTime(timezone=True),
            nullable=True,
        ),

        sa.Column(
            "published_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),

        sa.Column(
            "last_error",
            sa.Text(),
            nullable=True,
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),

        sa.CheckConstraint(
            "status IN ('pending', 'published', 'failed')",
            name="ck_outbox_events_status",
        ),

        sa.CheckConstraint(
            "attempts >= 0",
            name="ck_outbox_events_attempts",
        ),

        sa.ForeignKeyConstraint(
            ["org_id"],
            ["organizations.id"],
            ondelete="CASCADE",
        ),

        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "idx_outbox_events_pending",
        "outbox_events",
        ["status", "available_at", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "idx_outbox_events_pending",
        table_name="outbox_events",
    )

    op.drop_table("outbox_events")