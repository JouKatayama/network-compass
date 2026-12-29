import json
from datetime import UTC, datetime
from typing import get_args

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.growth.domain.governance import GrowthAuditEvent
from app.growth.domain.profile import GrowthProfile, SupportMode
from app.infrastructure.persistence.models import (
    GrowthAuditEventRecord,
    GrowthProfileRecord,
)


def _utc(value: datetime) -> datetime:
    """Times are kept in UTC; a database that drops the zone (SQLite) gets it back here."""
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


class SqlAlchemyGrowthAuditStore:
    def __init__(self, session: Session) -> None:
        self._session = session

    def append(self, event: GrowthAuditEvent) -> None:
        self._session.add(
            GrowthAuditEventRecord(
                event_id=event.event_id,
                occurred_at=event.occurred_at,
                actor_id=event.actor_id,
                payload=event.model_dump_json(),
            )
        )
        self._session.commit()

    def list_recent(self, limit: int) -> tuple[GrowthAuditEvent, ...]:
        rows = self._session.scalars(
            select(GrowthAuditEventRecord)
            .order_by(
                GrowthAuditEventRecord.occurred_at.desc(),
                GrowthAuditEventRecord.event_id.desc(),
            )
            .limit(limit)
        )
        return tuple(GrowthAuditEvent.model_validate_json(r.payload) for r in rows)


class SqlAlchemyGrowthProfileStore:
    """A member's own profile. Every call names the member; there is no call without one."""

    def __init__(self, session: Session) -> None:
        self._session = session

    @staticmethod
    def _profile(row: GrowthProfileRecord) -> GrowthProfile:
        # A mode this version does not know reads as not chosen, never as a server error.
        mode = row.support_mode
        known: SupportMode | None = mode if mode in get_args(SupportMode) else None  # type: ignore[assignment]
        return GrowthProfile(
            support_mode=known,
            focus=tuple(json.loads(row.focus)),
            experiences=tuple(json.loads(row.experiences)),
            chosen_opportunities=tuple(json.loads(row.chosen_opportunities)),
            created_at=_utc(row.created_at),
            updated_at=_utc(row.updated_at),
        )

    def get(self, actor_id: str) -> GrowthProfile | None:
        row = self._session.get(GrowthProfileRecord, actor_id)
        return None if row is None else self._profile(row)

    def put(self, actor_id: str, profile: GrowthProfile) -> None:
        row = self._session.get(GrowthProfileRecord, actor_id)
        if row is None:
            row = GrowthProfileRecord(actor_id=actor_id, created_at=profile.created_at)
            self._session.add(row)
        row.support_mode = profile.support_mode
        row.focus = json.dumps(profile.focus, ensure_ascii=False)
        row.experiences = json.dumps(profile.experiences, ensure_ascii=False)
        row.chosen_opportunities = json.dumps(profile.chosen_opportunities, ensure_ascii=False)
        row.updated_at = profile.updated_at
        self._session.commit()

    def remove(self, actor_id: str) -> bool:
        row = self._session.get(GrowthProfileRecord, actor_id)
        if row is None:
            return False
        self._session.delete(row)
        self._session.commit()
        return True

    # Retention: by age alone. These never read what a profile says or whose it is.

    def count_older_than(self, cutoff: datetime) -> int:
        return int(
            self._session.scalar(
                select(func.count())
                .select_from(GrowthProfileRecord)
                .where(GrowthProfileRecord.updated_at < cutoff)
            )
            or 0
        )

    def delete_older_than(self, cutoff: datetime) -> int:
        result = self._session.execute(
            delete(GrowthProfileRecord).where(GrowthProfileRecord.updated_at < cutoff)
        )
        return int(result.rowcount or 0)  # type: ignore[attr-defined]
