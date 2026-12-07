
from uuid import uuid4
from unittest.mock import MagicMock

from sqlalchemy.dialects import postgresql

from app.repositories.document_repository import (
    get_document,
    get_organization_documents,
)


def test_get_document_filters_by_document_and_org():
    db = MagicMock()

    document_id = uuid4()
    org_id = uuid4()

    db.scalar.return_value = None

    get_document(
        db=db,
        document_id=document_id,
        org_id=org_id,
    )

    statement = db.scalar.call_args[0][0]

    sql = str(
        statement.compile(
            dialect=postgresql.dialect()
        )
    )

    assert "documents.id" in sql
    assert "documents.org_id" in sql


def test_list_documents_filters_by_org():
    db = MagicMock()

    db.scalars.return_value.all.return_value = []

    org_id = uuid4()

    get_organization_documents(
        db=db,
        org_id=org_id,
    )

    statement = db.scalars.call_args[0][0]

    sql = str(
        statement.compile(
            dialect=postgresql.dialect()
        )
    )

    assert "documents.org_id" in sql
    assert "LIMIT" in sql
    assert "OFFSET" in sql
