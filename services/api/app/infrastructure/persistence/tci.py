from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.infrastructure.persistence.models import (
    TciAuditEventRecord,
    TciFeedbackRecord,
    TciOnboardingCheckRecord,
    TciOnboardingOwnItemRecord,
    TciPreferenceRecord,
)
from app.tci.domain.enums import ItemKind
from app.tci.domain.governance import TciAuditEvent
from app.tci.domain.onboarding import OwnItem, PhaseId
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

    def remove_all(self, actor_id: str) -> None:
        self._session.execute(
            delete(TciFeedbackRecord).where(TciFeedbackRecord.actor_id == actor_id)
        )
        self._session.commit()

    def count_older_than(self, cutoff: datetime) -> int:
        return int(
            self._session.scalar(
                select(func.count())
                .select_from(TciFeedbackRecord)
                .where(TciFeedbackRecord.updated_at < cutoff)
            )
            or 0
        )

    def delete_older_than(self, cutoff: datetime) -> int:
        """For the retention command. It does not commit: the command settles it."""
        removed = self._session.execute(
            delete(TciFeedbackRecord).where(TciFeedbackRecord.updated_at < cutoff)
        )
        return int(removed.rowcount)  # type: ignore[attr-defined]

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


class SqlAlchemyTciOnboardingStore:
    """A member's own plan: their ticks and the items they added. Every read names the member."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def own_items(self, actor_id: str, project_id: str) -> tuple[OwnItem, ...]:
        rows = self._session.scalars(
            select(TciOnboardingOwnItemRecord)
            .where(
                TciOnboardingOwnItemRecord.actor_id == actor_id,
                TciOnboardingOwnItemRecord.project_id == project_id,
            )
            .order_by(TciOnboardingOwnItemRecord.created_at, TciOnboardingOwnItemRecord.item_id)
        )
        return tuple(OwnItem(item_id=r.item_id, phase=PhaseId(r.phase), text=r.text) for r in rows)

    def checked(self, actor_id: str, project_id: str) -> frozenset[str]:
        rows = self._session.scalars(
            select(TciOnboardingCheckRecord.item_id).where(
                TciOnboardingCheckRecord.actor_id == actor_id,
                TciOnboardingCheckRecord.project_id == project_id,
            )
        )
        return frozenset(rows)

    def put_own(self, actor_id: str, project_id: str, item: OwnItem, at: datetime) -> None:
        row = self._session.get(TciOnboardingOwnItemRecord, (actor_id, project_id, item.item_id))
        if row is None:
            self._session.add(
                TciOnboardingOwnItemRecord(
                    actor_id=actor_id,
                    project_id=project_id,
                    item_id=item.item_id,
                    phase=item.phase.value,
                    text=item.text,
                    created_at=at,
                )
            )
        else:
            row.phase = item.phase.value
            row.text = item.text
        self._session.commit()

    def remove_own(self, actor_id: str, project_id: str, item_id: str) -> None:
        row = self._session.get(TciOnboardingOwnItemRecord, (actor_id, project_id, item_id))
        if row is not None:
            self._session.delete(row)
        tick = self._session.get(TciOnboardingCheckRecord, (actor_id, project_id, item_id))
        if tick is not None:
            self._session.delete(tick)
        self._session.commit()

    def set_checked(
        self, actor_id: str, project_id: str, item_id: str, checked: bool, at: datetime
    ) -> None:
        row = self._session.get(TciOnboardingCheckRecord, (actor_id, project_id, item_id))
        if checked and row is None:
            self._session.add(
                TciOnboardingCheckRecord(
                    actor_id=actor_id, project_id=project_id, item_id=item_id, checked_at=at
                )
            )
        elif not checked and row is not None:
            self._session.delete(row)
        self._session.commit()

    def forget_checks(self, actor_id: str, project_id: str, item_ids: frozenset[str]) -> None:
        self._session.execute(
            delete(TciOnboardingCheckRecord).where(
                TciOnboardingCheckRecord.actor_id == actor_id,
                TciOnboardingCheckRecord.project_id == project_id,
                TciOnboardingCheckRecord.item_id.in_(sorted(item_ids)),
            )
        )
        self._session.commit()

    def clear(self, actor_id: str, project_id: str) -> None:
        self._session.execute(
            delete(TciOnboardingCheckRecord).where(
                TciOnboardingCheckRecord.actor_id == actor_id,
                TciOnboardingCheckRecord.project_id == project_id,
            )
        )
        self._session.execute(
            delete(TciOnboardingOwnItemRecord).where(
                TciOnboardingOwnItemRecord.actor_id == actor_id,
                TciOnboardingOwnItemRecord.project_id == project_id,
            )
        )
        self._session.commit()
