"""The member's own Learning Journal. Each call is authorised and logged before anything is read.

Every store call names the member, and only the member: there is no call that reads another
person's entries, and none that reads all of them. The audit holds codes only, never an entry id,
a date, or what was written.
"""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Protocol
from uuid import uuid4

from app.journal.application.access import AccessGate
from app.journal.domain.entry import (
    MAX_ENTRIES,
    EntryBody,
    JournalEntry,
    JournalExport,
    JournalList,
)
from app.journal.domain.governance import JournalAction


class EntryNotFoundError(LookupError):
    """There is no such entry of the member's own. Someone else's entry looks the same."""


class EntryLimitError(ValueError):
    """The member already has as many entries as are allowed."""


class EntryStore(Protocol):
    def list_for(self, actor_id: str) -> tuple[JournalEntry, ...]: ...

    def get(self, actor_id: str, entry_id: str) -> JournalEntry | None: ...

    def put(self, actor_id: str, entry: JournalEntry) -> None: ...

    def remove(self, actor_id: str, entry_id: str) -> bool: ...

    def clear(self, actor_id: str) -> int: ...


class JournalService:
    def __init__(
        self,
        gate: AccessGate,
        store: EntryStore,
        *,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        new_id: Callable[[], str] = lambda: f"jr-{uuid4().hex[:16]}",
    ) -> None:
        self._gate = gate
        self._store = store
        self._now = now
        self._new_id = new_id

    @property
    def _actor_id(self) -> str:
        return self._gate.actor.actor_id

    def _own(self) -> tuple[JournalEntry, ...]:
        # Newest day first; the same day, the one written last first.
        return tuple(
            sorted(
                self._store.list_for(self._actor_id),
                key=lambda e: (e.entry_on, e.created_at, e.entry_id),
                reverse=True,
            )
        )

    def entries(self) -> JournalList:
        self._gate.require(JournalAction.VIEW_OWN, detail="journal_list")
        return JournalList(entries=self._own())

    def create(self, body: EntryBody) -> JournalEntry:
        self._gate.require(JournalAction.WRITE_OWN, detail="journal_created")
        if len(self._store.list_for(self._actor_id)) >= MAX_ENTRIES:
            # The refusal is on the trail as a refusal, not only the allowed attempt (FR-GRW-01.3).
            self._gate.hidden(JournalAction.WRITE_OWN, detail="journal_limit")
            raise EntryLimitError(MAX_ENTRIES)
        at = self._now()
        entry = JournalEntry(
            entry_id=self._new_id(),
            entry_on=body.entry_on,
            learned=body.learned,
            next_step=body.next_step,
            created_at=at,
            updated_at=at,
        )
        self._store.put(self._actor_id, entry)
        return entry

    def update(self, entry_id: str, body: EntryBody) -> JournalEntry:
        self._gate.require(JournalAction.WRITE_OWN, detail="journal_updated")
        current = self._store.get(self._actor_id, entry_id)
        if current is None:
            self._gate.hidden(JournalAction.WRITE_OWN)
            raise EntryNotFoundError(entry_id)
        entry = current.model_copy(
            update={
                "entry_on": body.entry_on,
                "learned": body.learned,
                "next_step": body.next_step,
                "updated_at": self._now(),
            }
        )
        self._store.put(self._actor_id, entry)
        return entry

    def delete(self, entry_id: str) -> None:
        self._gate.require(JournalAction.DELETE_OWN, detail="journal_removed")
        if not self._store.remove(self._actor_id, entry_id):
            self._gate.hidden(JournalAction.DELETE_OWN)
            raise EntryNotFoundError(entry_id)

    def delete_all(self) -> None:
        self._gate.require(JournalAction.DELETE_OWN, detail="journal_removed_all")
        self._store.clear(self._actor_id)

    def export(self) -> JournalExport:
        """Everything the member has written, in one document the member can keep."""
        self._gate.require(JournalAction.EXPORT_OWN, detail="journal_export")
        return JournalExport(exported_at=self._now(), entries=self._own())
