from typing import Any
from uuid import UUID
from datetime import datetime, timezone, timedelta

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.models.outbox_event import OutboxEvent


def create_outbox_event(
    db: Session,
    org_id: UUID,
    aggregate_type: str,
    aggregate_id: UUID,
    event_type: str,
    payload: dict[str, Any],
) -> OutboxEvent:
    """
    Create an outbox event inside the current database transaction.

    This function does not commit. The service layer owns the transaction.
    """

    event = OutboxEvent(
        org_id=org_id,
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        event_type=event_type,
        payload=payload,
    )

    db.add(event)
    db.flush()

    return event


def claim_pending_events(
    db: Session,
    batch_size: int = 10,
    lock_seconds: int = 60,
) -> list[dict[str, Any]]:
    """
    Claim available pending events.

    FOR UPDATE SKIP LOCKED allows multiple dispatchers to
    work concurrently without claiming the same event.

    The caller must commit the transaction after this function.
    """

    now = datetime.now(timezone.utc)

    statement = (
        select(OutboxEvent)
        .where(
            OutboxEvent.status == "pending",
            OutboxEvent.available_at <= now,
            or_(
                OutboxEvent.locked_until.is_(None),
                OutboxEvent.locked_until <= now,
            ),
        )
        .order_by(
            OutboxEvent.created_at.asc(),
            OutboxEvent.id.asc(),
        )
        .limit(batch_size)
        .with_for_update(skip_locked=True)
    )

    events = db.scalars(statement).all()

    claimed_events = []

    for event in events:
        event.locked_until = now + timedelta(seconds=lock_seconds)
        event.attempts += 1

        claimed_events.append(
            {
                "id": str(event.id),
                "org_id": str(event.org_id),
                "aggregate_type": event.aggregate_type,
                "aggregate_id": str(event.aggregate_id),
                "event_type": event.event_type,
                "payload": event.payload,
                "attempts": event.attempts,
            }
        )

    db.flush()

    return claimed_events


def mark_event_published(
    db: Session,
    event_id: UUID,
) -> bool:
    """
    Mark an event as published after successful RQ enqueueing.
    """

    now = datetime.now(timezone.utc)

    statement = (
        update(OutboxEvent)
        .where(
            OutboxEvent.id == event_id,
            OutboxEvent.status == "pending",
        )
        .values(
            status="published",
            published_at=now,
            locked_until=None,
            last_error=None,
        )
    )

    result = db.execute(statement)

    return result.rowcount == 1


def mark_event_publish_failed(
    db: Session,
    event_id: UUID,
    attempts: int,
    error_message: str,
    max_attempts: int = 5,
) -> None:
    """
    Schedule a failed publishing attempt for retry.

    After max_attempts, mark the event failed.
    """

    now = datetime.now(timezone.utc)

    if attempts >= max_attempts:
        new_status = "failed"
        next_available_at = now
    else:
        new_status = "pending"

        # Exponential backoff: 5, 10, 20, 40 seconds.
        delay_seconds = min(
            5 * (2 ** max(attempts - 1, 0)),
            300,
        )

        next_available_at = now + timedelta(
            seconds=delay_seconds
        )

    statement = (
        update(OutboxEvent)
        .where(
            OutboxEvent.id == event_id,
            OutboxEvent.status == "pending",
        )
        .values(
            status=new_status,
            available_at=next_available_at,
            locked_until=None,
            last_error=error_message[:4000],
        )
    )

    db.execute(statement)


def get_outbox_event(
    db: Session,
    event_id: UUID,
) -> OutboxEvent | None:
    return db.get(OutboxEvent, event_id)