"""The recommendation-effect measurement (ADR-019, option B). No API or screen reads it.

Participants are those who agreed through an HR form and were registered by the PoV operator with an
offline command. The service never commits; the caller settles one change at a time. It has no
read path for one person's history, because none is kept: a window holds two yes/no facts and is
dropped when it closes, leaving only a count in a month.
"""

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from app.domain.effect_measurement import (
    MIN_CELL,
    Cell,
    CellKey,
    Cohort,
    Report,
    Window,
    add_closed,
    arm_of,
    build_report,
    cohort_of,
    pseudonym,
    roll_up,
)
from app.domain.enums import HireType


class IraStore(Protocol):
    def cohort_of_participant(self, pseudonym: str) -> Cohort | None: ...
    def add_participant(self, pseudonym: str, cohort: Cohort, at: datetime) -> bool: ...
    def remove_participant(self, pseudonym: str) -> bool: ...
    def participants_by_cohort(self) -> dict[Cohort, int]: ...
    def window(self, pseudonym: str) -> Window | None: ...
    def put_window(self, window: Window) -> None: ...
    def due_windows(self, today: date) -> list[Window]: ...
    def count_windows(self) -> int: ...
    def delete_windows(self, pseudonyms: list[str]) -> None: ...
    def clear(self, *, counters: bool) -> None: ...
    def counters(self) -> dict[CellKey, Cell]: ...
    def put_counters(self, cells: dict[CellKey, Cell]) -> None: ...


class Registration(StrEnum):
    REGISTERED = "registered"
    ALREADY = "already"
    NOT_ELIGIBLE = "not_eligible"


@dataclass(frozen=True, slots=True)
class Status:
    """Counts only. It names no one and says nothing of any arm."""

    participants: dict[Cohort, int]
    open_windows: int
    due_windows: int


@dataclass(frozen=True, slots=True)
class Purge:
    """What ending the PoV removes, as counts."""

    participants: int
    windows: int
    counters: int

    @property
    def total(self) -> int:
        return self.participants + self.windows + self.counters


class NotConfigured(Exception):
    """The holdout share is not decided, so no one can be put into an arm."""


class EffectMeasurement:
    def __init__(self, store: IraStore, *, key: bytes, holdout_per_mille: int | None) -> None:
        pseudonym(key, UUID(int=0))  # refuses a key that is too short, before anything is stored
        self._store = store
        self._key = key
        self._holdout = holdout_per_mille

    def _pseudonym(self, person_id: UUID) -> str:
        return pseudonym(self._key, person_id)

    def check_registration(self, person_id: UUID, hire_type: HireType) -> Registration:
        """What register would do, without writing anything."""
        if cohort_of(hire_type) is None:
            return Registration.NOT_ELIGIBLE
        if self._store.cohort_of_participant(self._pseudonym(person_id)) is not None:
            return Registration.ALREADY
        return Registration.REGISTERED

    def register(self, person_id: UUID, hire_type: HireType, at: datetime) -> Registration:
        cohort = cohort_of(hire_type)
        if cohort is None:
            return Registration.NOT_ELIGIBLE
        if self._store.add_participant(self._pseudonym(person_id), cohort, at):
            return Registration.REGISTERED
        return Registration.ALREADY

    def is_registered(self, person_id: UUID) -> bool:
        return self._store.cohort_of_participant(self._pseudonym(person_id)) is not None

    def revoke(self, person_id: UUID) -> bool:
        return self._store.remove_participant(self._pseudonym(person_id))

    def open_window(self, person_id: UUID, today: date) -> Window | None:
        """The person's window: the existing one if there is one, a new one if they take part."""
        if self._holdout is None:
            raise NotConfigured("NETWORK_COMPASS_IRA_HOLDOUT_PER_MILLE is not set")
        who = self._pseudonym(person_id)
        existing = self._store.window(who)
        if existing is not None:
            return existing
        cohort = self._store.cohort_of_participant(who)
        if cohort is None:
            return None
        arm = arm_of(self._key, person_id, holdout_per_mille=self._holdout)
        window = Window(who, arm, cohort, today)
        self._store.put_window(window)
        return window

    def record_recommendation(self, person_id: UUID, today: date) -> bool:
        window = self._store.window(self._pseudonym(person_id))
        if window is None or not window.is_open(today):
            return False
        self._store.put_window(window.with_recommendation(today))
        return True

    def record_contact(self, person_id: UUID, today: date) -> bool:
        window = self._store.window(self._pseudonym(person_id))
        if window is None or not window.is_open(today):
            return False
        self._store.put_window(window.with_contact(today))
        return True

    def close_due(self, today: date) -> int:
        """Fold every window past its end into the counters and drop it."""
        due = self._store.due_windows(today)
        if not due:
            return 0
        cells = self._store.counters()
        for window in due:
            cells = add_closed(cells, window)
        self._store.put_counters(cells)
        self._store.delete_windows([w.person for w in due])
        return len(due)

    def status(self, today: date) -> Status:
        return Status(
            participants=self._store.participants_by_cohort(),
            open_windows=self._store.count_windows(),
            due_windows=len(self._store.due_windows(today)),
        )

    def pending_purge(self, *, include_counters: bool) -> Purge:
        return Purge(
            participants=sum(self._store.participants_by_cohort().values()),
            windows=self._store.count_windows(),
            counters=len(self._store.counters()) if include_counters else 0,
        )

    def purge(self, *, include_counters: bool) -> Purge:
        """End of the PoV: drop who took part and every open window, uncounted.

        The counters are the result, so they stay unless the operator asks for them to go too.
        """
        removed = self.pending_purge(include_counters=include_counters)
        self._store.clear(counters=include_counters)
        return removed

    def report(self, *, by_month: bool = False) -> Report:
        """The small-cell rule always applies: there is no way to lower it from here."""
        cells = self._store.counters()
        return build_report(cells if by_month else roll_up(cells), min_cell=MIN_CELL)
