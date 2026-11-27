from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.persistence.models import TciAuditEventRecord
from app.tci.domain.governance import TciAuditEvent


class SqlAlchemyTciAuditStore:
    def __init__(self, session: Session) -> None:
        self._session = session

    def append(self, event: TciAuditEvent) -> None:
        self._session.add(
            TciAuditEventRecord(
                event_id=event.event_id,
                occurred_at=event.occurred_at,
                actor_id=event.actor_id,
                payload=event.model_dump_json(),
            )
        )
        self._session.commit()

    def list_recent(self, limit: int) -> tuple[TciAuditEvent, ...]:
        rows = self._session.scalars(
            select(TciAuditEventRecord)
            .order_by(TciAuditEventRecord.occurred_at.desc(), TciAuditEventRecord.event_id.desc())
            .limit(limit)
        )
        return tuple(TciAuditEvent.model_validate_json(r.payload) for r in rows)
