from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.infrastructure.persistence.models import JournalAuditEventRecord, JournalEntryRecord
from app.journal.domain.entry import JournalEntry
from app.journal.domain.governance import JournalAuditEvent


def _utc(value: datetime) -> datetime:
    """Times are kept in UTC; a database that drops the zone (SQLite) gets it back here."""
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


class SqlAlchemyJournalAuditStore:
    def __init__(self, session: Session) -> None:
        self._session = session

    def append(self, event: JournalAuditEvent) -> None:
        self._session.add(
            JournalAuditEventRecord(
                event_id=event.event_id,
                occurred_at=event.occurred_at,
                actor_id=event.actor_id,
                payload=event.model_dump_json(),
            )
        )
        self._session.commit()

    def list_recent(self, limit: int) -> tuple[JournalAuditEvent, ...]:
        rows = self._session.scalars(
            select(JournalAuditEventRecord)
            .order_by(
                JournalAuditEventRecord.occurred_at.desc(),
                JournalAuditEventRecord.event_id.desc(),
            )
            .limit(limit)
        )
        return tuple(JournalAuditEvent.model_validate_json(r.payload) for r in rows)


class SqlAlchemyJournalEntryStore:
    """A member's own entries. Every call names the member; there is no call without one."""

    def __init__(self, session: Session) -> None:
        self._session = session

    @staticmethod
    def _entry(row: JournalEntryRecord) -> JournalEntry:
        return JournalEntry(
            entry_id=row.entry_id,
            entry_on=row.entry_on,
            learned=row.learned,
            next_step=row.next_step,
            created_at=_utc(row.created_at),
            updated_at=_utc(row.updated_at),
        )

    def list_for(self, actor_id: str) -> tuple[JournalEntry, ...]:
        rows = self._session.scalars(
            select(JournalEntryRecord).where(JournalEntryRecord.actor_id == actor_id)
        )
        return tuple(self._entry(r) for r in rows)

    def get(self, actor_id: str, entry_id: str) -> JournalEntry | None:
        row = self._session.get(JournalEntryRecord, (actor_id, entry_id))
        return None if row is None else self._entry(row)

    def put(self, actor_id: str, entry: JournalEntry) -> None:
        row = self._session.get(JournalEntryRecord, (actor_id, entry.entry_id))
        if row is None:
            self._session.add(
                JournalEntryRecord(
                    actor_id=actor_id,
                    entry_id=entry.entry_id,
                    entry_on=entry.entry_on,
                    learned=entry.learned,
                    next_step=entry.next_step,
                    created_at=entry.created_at,
                    updated_at=entry.updated_at,
                )
            )
        else:
            row.entry_on = entry.entry_on
            row.learned = entry.learned
            row.next_step = entry.next_step
            row.updated_at = entry.updated_at
        self._session.commit()

    def remove(self, actor_id: str, entry_id: str) -> bool:
        row = self._session.get(JournalEntryRecord, (actor_id, entry_id))
        if row is None:
            return False
        self._session.delete(row)
        self._session.commit()
        return True

    def clear(self, actor_id: str) -> int:
        result = self._session.execute(
            delete(JournalEntryRecord).where(JournalEntryRecord.actor_id == actor_id)
        )
        self._session.commit()
        return int(result.rowcount or 0)  # type: ignore[attr-defined]

    # Retention: by age alone. These never read what an entry says or whose it is.

    def count_older_than(self, cutoff: datetime) -> int:
        return int(
            self._session.scalar(
                select(func.count())
                .select_from(JournalEntryRecord)
                .where(JournalEntryRecord.updated_at < cutoff)
            )
            or 0
        )

    def delete_older_than(self, cutoff: datetime) -> int:
        result = self._session.execute(
            delete(JournalEntryRecord).where(JournalEntryRecord.updated_at < cutoff)
        )
        return int(result.rowcount or 0)  # type: ignore[attr-defined]
