# This repository is responsible only for inserting and querying audit records. It does not commit transactions; the service owns the transaction.
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog


def create_audit_log(
    db: Session,
    org_id: UUID,
    user_id: UUID | None,
    action: str,
    resource: str,
    resource_id: str | None = None,
    detail: dict[str, Any] | None = None,
) -> AuditLog:
    audit_log = AuditLog(
        org_id=org_id,
        user_id=user_id,
        action=action,
        resource=resource,
        resource_id=resource_id,
        detail=detail,
    )

    db.add(audit_log)

    # Send the INSERT to PostgreSQL without committing.
    db.flush()

    return audit_log


def get_organization_audit_logs(
    db: Session,
    org_id: UUID,
    limit: int = 50,
    offset: int = 0,
) -> list[AuditLog]:
    statement = (
        select(AuditLog)
        .where(AuditLog.org_id == org_id)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
        .offset(offset)
    )

    return list(db.scalars(statement).all())
