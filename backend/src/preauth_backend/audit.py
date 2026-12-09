"""Append-only audit trail."""

import uuid

from sqlalchemy.orm import Session

from .models import AuditEvent, User


def record(
    session: Session,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID | str,
    *,
    case_id: uuid.UUID | None = None,
    actor: User | None = None,
    detail: dict | None = None,
) -> AuditEvent:
    event = AuditEvent(
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        case_id=case_id,
        actor_id=actor.id if actor else None,
        detail=detail,
    )
    session.add(event)
    return event
