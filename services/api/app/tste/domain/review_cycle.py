"""A review cycle as it is stored and read (ADR-024 Q-2, Q-3, Q-4).

Each change makes a new version; nothing is rewritten. A deliverable's original due date never
changes across versions: a new date goes in ``revised_due``, so success can still be judged
against the original (M01). Support requests tied to a slot add time to the cycle only when they
count (accepted, confirmed, not taken back, not expired); otherwise they are at most "would cover
it if confirmed" (M06).

The view gives per-deliverable minutes, reasons and states. It names no person and adds nothing up
per person (HC-T1): support time enters as an opaque resource key and never leaves the function.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime, timedelta
from enum import StrEnum
from zoneinfo import ZoneInfo

from pydantic import AwareDatetime, Field, model_validator

from app.tste.domain.base import TsteModel
from app.tste.domain.governance import TsteRole
from app.tste.domain.models import Identifier
from app.tste.domain.personal import RequestState, StaleWriteError, StoredSupportRequest
from app.tste.domain.review_week import (
    DEFAULT_CHOICE_BUDGET,
    DayMinutes,
    Item,
    Origin,
    Part,
    PartResult,
    Readiness,
    Registration,
    ScopeSnapshot,
    SearchStatus,
    Slot,
    StopReason,
    WeekReason,
    assess_week,
)

MAX_ITEMS = 50
MAX_SLOTS = 200
# The most business days the day-by-day view shows (two weeks).
MAX_DAYS = 14


class Adjustment(StrEnum):
    """Why a version was made. Codes only: no free text reaches the record."""

    INITIAL = "initial"
    LATE_ADD = "late_add"
    DEFERRED = "deferred"
    CANCELLED = "cancelled"
    REVISED_DUE = "revised_due"
    CORRECTION = "correction"


class ReviewCycleInput(TsteModel):
    """What a PL sends to make the first or the next version of a cycle."""

    cycle_id: Identifier
    as_of: AwareDatetime
    decision_by: AwareDatetime
    items: tuple[Item, ...] = Field(min_length=1, max_length=MAX_ITEMS)
    slots: tuple[Slot, ...] = Field(default=(), max_length=MAX_SLOTS)
    resource_limits: dict[str, int] = Field(default_factory=dict)
    daily_limits: dict[str, int] = Field(default_factory=dict)
    zone: str = "Asia/Tokyo"
    holidays: tuple[date, ...] = ()
    calendar_version: str = Field(default="none", min_length=1, max_length=40)
    origin: Origin = Origin.OBSERVED
    adjustment: Adjustment = Adjustment.INITIAL
    # Required for every version after the first: the version this change was based on.
    expected_revision: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def _support_keys_are_reserved(self) -> ReviewCycleInput:
        if any(s.resource.startswith(SUPPORT_PREFIX) for s in self.slots):
            raise ValueError(f"resource keys starting with {SUPPORT_PREFIX!r} are reserved")
        return self


class ReviewCycleVersion(TsteModel):
    dataset_id: Identifier
    scope: ScopeSnapshot
    slots: tuple[Slot, ...] = ()
    origin: Origin = Origin.OBSERVED
    adjustment: Adjustment
    created_at: datetime
    created_by_role: TsteRole


SUPPORT_PREFIX = "support:"


def next_version(
    previous: ReviewCycleVersion | None,
    data: ReviewCycleInput,
    *,
    dataset_id: str,
    role: TsteRole,
    now: datetime,
) -> ReviewCycleVersion:
    """The new version. Refuses a stale base, a changed original due date, or a deliverable that
    disappears (it is deferred or cancelled instead, so it stays on the record)."""
    if previous is None:
        if data.expected_revision not in (None, 0):
            raise StaleWriteError(data.cycle_id)
        version = 1
    else:
        if data.expected_revision != previous.scope.version:
            raise StaleWriteError(data.cycle_id)
        version = previous.scope.version + 1
        before = {i.item_id: i for i in previous.scope.items}
        now_items = {i.item_id: i for i in data.items}
        for item_id, old in before.items():
            new = now_items.get(item_id)
            if new is None:
                raise ValueError(
                    f"{item_id} cannot be dropped; mark it deferred or cancelled instead"
                )
            if new.due != old.due:
                raise ValueError(
                    f"the original due date of {item_id} cannot change; set revised_due instead"
                )
        for item_id, new in now_items.items():
            if item_id not in before and new.registration is not Registration.LATE_ADD:
                raise ValueError(f"{item_id} was added after the scope was fixed: use late_add")
    scope = ScopeSnapshot(
        cycle_id=data.cycle_id,
        as_of=data.as_of,
        decision_by=data.decision_by,
        items=data.items,
        version=version,
        resource_limits=data.resource_limits,
        daily_limits=data.daily_limits,
        zone=data.zone,
        holidays=data.holidays,
        calendar_version=data.calendar_version,
    )
    return ReviewCycleVersion(
        dataset_id=dataset_id,
        scope=scope,
        slots=data.slots,
        origin=data.origin,
        adjustment=data.adjustment,
        created_at=now,
        created_by_role=role,
    )


def open_parts(version: ReviewCycleVersion) -> frozenset[str]:
    """Parts a support slot may still be asked for: those of deliverables in scope."""
    return frozenset(
        p.part_id
        for i in version.scope.items
        if i.registration in (Registration.IN_SCOPE, Registration.LATE_ADD)
        for p in i.parts
    )


def support_slots(
    version: ReviewCycleVersion,
    requests: tuple[StoredSupportRequest, ...],
    experts: Mapping[str, str],
    now: datetime,
) -> tuple[Slot, ...]:
    """Slots from support requests tied to this cycle.

    ``experts`` maps an offer to the person behind it, so one person's offers share one resource
    and their minutes are never counted twice. A request that is pending or accepted but not
    confirmed gives unconfirmed time; withdrawn, declined, revoked or expired gives none.
    """
    parts = open_parts(version)
    found: list[Slot] = []
    for stored in sorted(requests, key=lambda r: r.request.request_id):
        slot = stored.slot
        if slot is None or slot.cycle_id != version.scope.cycle_id or slot.part_id not in parts:
            continue
        if stored.state(now) not in (RequestState.PENDING, RequestState.ACCEPTED):
            continue
        expert = experts.get(stored.request.offer_id)
        if expert is None:
            continue
        found.append(
            Slot(
                slot_id=f"{SUPPORT_PREFIX}{stored.request.request_id}",
                resource=f"{SUPPORT_PREFIX}{expert}",
                start=slot.start,
                minutes=slot.minutes,
                parts=(slot.part_id,),
                confirmed=stored.slot_counts(now),
                origin=version.origin,
            )
        )
    return tuple(found)


class Totals(TsteModel):
    registered: int
    covered: int
    unknown: int
    short: int
    # Minutes over the deliverables in scope: what they need, what confirmed time covers, the gap.
    need_min: int = 0
    usable_min: int = 0
    gap_min: int = 0


class CycleDay(TsteModel):
    """A business day the view shows, read in the cycle's time zone."""

    day: date
    holiday: bool = False


class SlotSource(StrEnum):
    PLANNED = "planned"  # time the cycle itself offers
    SUPPORT = "support"  # time from a support request tied to the cycle


class SlotWindow(TsteModel):
    """When time a part may use is offered. Never who offers it: no resource key, no id."""

    start: datetime
    minutes: int
    confirmed: bool
    source: SlotSource


class PartView(TsteModel):
    """One piece of work in a deliverable: its conditions and what the confirmed time covers."""

    part_id: str
    role: str
    minutes: int
    latest: datetime | None
    requires: tuple[str, ...]
    independent: bool
    single_assignee: bool
    continuous: bool
    allocated_min: int
    gap_min: int
    reasons: tuple[WeekReason, ...]
    windows: tuple[SlotWindow, ...]


class ItemView(TsteModel):
    item_id: str
    registration: Registration
    due: datetime
    revised_due: datetime | None
    need_min: int
    usable_min: int
    gap_min: int
    gap_if_confirmed_min: int
    readiness: Readiness
    blockers: tuple[WeekReason, ...]
    # Confirmed minutes by business day in one best plan (several plans may do as well).
    by_day: tuple[DayMinutes, ...] = ()
    parts: tuple[PartView, ...] = ()


class VersionNote(TsteModel):
    version: int
    adjustment: Adjustment
    created_at: datetime


class ReviewCycleView(TsteModel):
    """The read model of v10 §6.3, per deliverable. No person, no per-person total."""

    cycle_id: str
    revision: int
    latest_revision: int
    as_of: datetime
    decision_by: datetime
    zone: str
    calendar_version: str
    environment: str = "synthetic"
    source_class: Origin
    search: SearchStatus
    stopped_because: StopReason | None
    choices_tried: int
    choices_total: int
    totals: Totals
    items: tuple[ItemView, ...]
    not_in_scope: tuple[str, ...]
    # The days from the point in time to the last due date, at most MAX_DAYS.
    days: tuple[CycleDay, ...] = ()
    # How much support time is tied to this cycle, as minutes only.
    support_confirmed_min: int
    support_unconfirmed_min: int
    history: tuple[VersionNote, ...]


def view_cycle(
    version: ReviewCycleVersion,
    history: tuple[ReviewCycleVersion, ...],
    support: tuple[Slot, ...],
    *,
    choice_budget: int = DEFAULT_CHOICE_BUDGET,
) -> ReviewCycleView:
    hypothetical = version.origin is Origin.HYPOTHETICAL
    result = assess_week(version.scope, (*version.slots, *support), choice_budget=choice_budget)
    by_id = {i.item_id: i for i in version.scope.items}
    slots = (*version.slots, *support)
    items = []
    for r in result.items:
        item = by_id[r.item_id]
        part_of = {p.part_id: p for p in item.parts}
        need = sum(p.minutes for p in item.parts)
        items.append(
            ItemView(
                item_id=r.item_id,
                registration=item.registration,
                due=item.due,
                revised_due=item.revised_due,
                need_min=need,
                usable_min=need - r.shortage,
                gap_min=r.shortage,
                gap_if_confirmed_min=r.shortage_if_confirmed,
                readiness=r.readiness,
                blockers=tuple(dict.fromkeys(reason for p in r.parts for reason in p.reasons)),
                by_day=r.by_day,
                parts=tuple(_part_view(part_of[pr.part_id], pr, slots) for pr in r.parts),
            )
        )
    count = {state: sum(1 for i in items if i.readiness is state) for state in Readiness}
    return ReviewCycleView(
        cycle_id=version.scope.cycle_id,
        revision=version.scope.version,
        latest_revision=max(v.scope.version for v in history),
        as_of=version.scope.as_of,
        decision_by=version.scope.decision_by,
        zone=version.scope.zone,
        calendar_version=result.calendar_version,
        source_class=Origin.HYPOTHETICAL if hypothetical else result.origin,
        search=result.search,
        stopped_because=result.stopped_because,
        choices_tried=result.choices_tried,
        choices_total=result.choices_total,
        totals=Totals(
            registered=len(items),
            covered=count[Readiness.COVERED],
            unknown=count[Readiness.UNKNOWN],
            short=count[Readiness.SHORT],
            need_min=sum(i.need_min for i in items),
            usable_min=sum(i.usable_min for i in items),
            gap_min=sum(i.gap_min for i in items),
        ),
        items=tuple(items),
        not_in_scope=result.not_in_scope,
        days=_days(version.scope, items),
        support_confirmed_min=sum(s.minutes for s in support if s.confirmed),
        support_unconfirmed_min=sum(s.minutes for s in support if not s.confirmed),
        history=tuple(
            VersionNote(version=v.scope.version, adjustment=v.adjustment, created_at=v.created_at)
            for v in sorted(history, key=lambda v: v.scope.version)
        ),
    )


def _days(scope: ScopeSnapshot, items: list[ItemView]) -> tuple[CycleDay, ...]:
    """Each calendar day from the point in time to the last due date (or the last day with time),
    in the cycle's zone, at most MAX_DAYS."""
    zone = ZoneInfo(scope.zone)
    first = scope.as_of.astimezone(zone).date()
    ends = [(i.revised_due or i.due).astimezone(zone).date() for i in items]
    ends += [d.day for i in items for d in i.by_day]
    last = max([first, *ends])
    count = min((last - first).days + 1, MAX_DAYS)
    holidays = set(scope.holidays)
    return tuple(
        CycleDay(day=first + timedelta(days=n), holiday=first + timedelta(days=n) in holidays)
        for n in range(count)
    )


def _part_view(part: Part, result: PartResult, slots: tuple[Slot, ...]) -> PartView:
    windows = sorted(
        (
            SlotWindow(
                start=s.start,
                minutes=s.minutes,
                confirmed=s.confirmed,
                source=(
                    SlotSource.SUPPORT
                    if s.resource.startswith(SUPPORT_PREFIX)
                    else SlotSource.PLANNED
                ),
            )
            for s in slots
            if part.part_id in s.parts
        ),
        key=lambda w: (w.start, w.minutes, w.source.value, w.confirmed),
    )
    return PartView(
        part_id=part.part_id,
        role=part.role,
        minutes=part.minutes,
        latest=part.latest,
        requires=part.requires,
        independent=part.independent,
        single_assignee=part.single_assignee or part.continuous,
        continuous=part.continuous,
        allocated_min=result.allocated,
        gap_min=result.shortage,
        reasons=result.reasons,
        windows=tuple(windows),
    )
