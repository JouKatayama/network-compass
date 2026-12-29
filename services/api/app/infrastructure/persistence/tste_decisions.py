from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.persistence.models import (
    TsteAuditEventRecord,
    TsteConfirmationRecord,
    TsteDecisionRecord,
)
from app.tste.domain.decision import ConfirmationRecord, DecisionRecord
from app.tste.domain.governance import AuditEvent


def _confirmation_record(confirmation: ConfirmationRecord) -> TsteConfirmationRecord:
    return TsteConfirmationRecord(
        confirmation_id=confirmation.confirmation_id,
        decision_id=confirmation.decision_id,
        created_at=confirmation.created_at,
        payload=confirmation.model_dump_json(),
    )


class SqlAlchemyTsteDecisionStore:
    def __init__(self, session: Session) -> None:
        self._session = session

    def save_decision(
        self, decision: DecisionRecord, confirmations: tuple[ConfirmationRecord, ...] = ()
    ) -> None:
        """The decision and the confirmations that come with it in one commit (FR-TSTE-09.11)."""
        self._session.add(
            TsteDecisionRecord(
                decision_id=decision.decision_id,
                run_id=decision.run_id,
                created_at=decision.created_at,
                payload=decision.model_dump_json(),
            )
        )
        for confirmation in confirmations:
            self._session.add(_confirmation_record(confirmation))
        self._session.commit()

    def save_confirmation(self, confirmation: ConfirmationRecord) -> None:
        self._session.add(_confirmation_record(confirmation))
        self._session.commit()

    def get_decision(self, decision_id: str) -> DecisionRecord | None:
        record = self._session.get(TsteDecisionRecord, decision_id)
        return None if record is None else DecisionRecord.model_validate_json(record.payload)

    def list_decisions(self, run_id: str) -> tuple[DecisionRecord, ...]:
        rows = self._session.scalars(
            select(TsteDecisionRecord)
            .where(TsteDecisionRecord.run_id == run_id)
            .order_by(TsteDecisionRecord.created_at, TsteDecisionRecord.decision_id)
        )
        return tuple(DecisionRecord.model_validate_json(r.payload) for r in rows)

    def list_all(self) -> tuple[DecisionRecord, ...]:
        rows = self._session.scalars(
            select(TsteDecisionRecord).order_by(
                TsteDecisionRecord.created_at, TsteDecisionRecord.decision_id
            )
        )
        return tuple(DecisionRecord.model_validate_json(r.payload) for r in rows)

    def list_confirmations(self, decision_id: str) -> tuple[ConfirmationRecord, ...]:
        rows = self._session.scalars(
            select(TsteConfirmationRecord)
            .where(TsteConfirmationRecord.decision_id == decision_id)
            .order_by(TsteConfirmationRecord.created_at, TsteConfirmationRecord.confirmation_id)
        )
        return tuple(ConfirmationRecord.model_validate_json(r.payload) for r in rows)


class SqlAlchemyTsteAuditStore:
    def __init__(self, session: Session) -> None:
        self._session = session

    def append(self, event: AuditEvent) -> None:
        self._session.add(
            TsteAuditEventRecord(
                event_id=event.event_id,
                occurred_at=event.occurred_at,
                actor_id=event.actor_id,
                payload=event.model_dump_json(),
            )
        )
        self._session.commit()

    def list_recent(self, limit: int) -> tuple[AuditEvent, ...]:
        rows = self._session.scalars(
            select(TsteAuditEventRecord)
            .order_by(TsteAuditEventRecord.occurred_at.desc(), TsteAuditEventRecord.event_id.desc())
            .limit(limit)
        )
        return tuple(AuditEvent.model_validate_json(r.payload) for r in rows)

    def list_by_actor(self, actor_id: str, limit: int) -> tuple[AuditEvent, ...]:
        rows = self._session.scalars(
            select(TsteAuditEventRecord)
            .where(TsteAuditEventRecord.actor_id == actor_id)
            .order_by(TsteAuditEventRecord.occurred_at.desc(), TsteAuditEventRecord.event_id.desc())
            .limit(limit)
        )
        return tuple(AuditEvent.model_validate_json(r.payload) for r in rows)
