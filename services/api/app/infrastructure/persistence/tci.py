from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.persistence.models import (
    TciAuditEventRecord,
    TciFeedbackRecord,
    TciPreferenceRecord,
)
from app.tci.domain.enums import ItemKind
from app.tci.domain.governance import TciAuditEvent
from app.tci.domain.preferences import FeedbackLabel, normalised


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


class SqlAlchemyTciFeedbackStore:
    def __init__(self, session: Session) -> None:
        self._session = session

    def put(
        self, actor_id: str, recommendation_id: str, label: FeedbackLabel, at: datetime
    ) -> None:
        row = self._session.get(TciFeedbackRecord, (actor_id, recommendation_id))
        if row is None:
            self._session.add(
                TciFeedbackRecord(
                    actor_id=actor_id,
                    recommendation_id=recommendation_id,
                    label=label.value,
                    updated_at=at,
                )
            )
        else:
            row.label = label.value
            row.updated_at = at
        self._session.commit()

    def remove(self, actor_id: str, recommendation_id: str) -> None:
        row = self._session.get(TciFeedbackRecord, (actor_id, recommendation_id))
        if row is not None:
            self._session.delete(row)
            self._session.commit()

    def given_by(
        self, actor_id: str, recommendation_ids: Sequence[str]
    ) -> dict[str, FeedbackLabel]:
        if not recommendation_ids:
            return {}
        rows = self._session.scalars(
            select(TciFeedbackRecord).where(
                TciFeedbackRecord.actor_id == actor_id,
                TciFeedbackRecord.recommendation_id.in_(list(recommendation_ids)),
            )
        )
        return {r.recommendation_id: FeedbackLabel(r.label) for r in rows}


class SqlAlchemyTciPreferenceStore:
    def __init__(self, session: Session) -> None:
        self._session = session

    def shown_kinds(self, actor_id: str) -> tuple[ItemKind, ...] | None:
        row = self._session.get(TciPreferenceRecord, actor_id)
        if row is None:
            return None
        return normalised(tuple(ItemKind(k) for k in row.shown_kinds.split(",") if k))

    def put_shown_kinds(self, actor_id: str, kinds: tuple[ItemKind, ...], at: datetime) -> None:
        text = ",".join(k.value for k in normalised(kinds))
        row = self._session.get(TciPreferenceRecord, actor_id)
        if row is None:
            self._session.add(
                TciPreferenceRecord(actor_id=actor_id, shown_kinds=text, updated_at=at)
            )
        else:
            row.shown_kinds = text
            row.updated_at = at
        self._session.commit()
