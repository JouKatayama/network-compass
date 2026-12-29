"""The week's review coordination, as pure functions (v10 proposal M01-M03, stage 1).

The calculation behind review cycles (ADR-024), tested against the synthetic reference week
SYN-2027-W03. Storing, serving and reading a cycle live in ``review_cycle.py`` and the
application and API layers, behind NETWORK_COMPASS_TSTE_REVIEW_CYCLES.

What it answers, for a fixed scope of deliverables and the review time on offer:

- M01: the scope is fixed at a point in time. A deliverable keeps its original due date even when a
  revised one is set, so success can still be judged against the original.
- M02: why a deliverable is or is not covered is kept apart from whether any plan was found:
  ``not_run``, ``found``, ``infeasible_proven`` are distinct, and the reasons stay after a plan is
  ruled out.
- M03: time is matched slot by slot inside the week. A resource's overlapping slots are merged, so
  the same minutes are never counted twice across roles or projects, and time after a part's limit
  never counts for it.

The allocation is an exact maximum flow over integer minutes, so a shortage it reports is the
smallest possible for the slots given, not the leftover of a greedy pass. Which part carries a
shortage, when several could, follows a fixed order (item, then part id) so the result is
deterministic. It decides nothing: it reports what the given time can and cannot cover.
"""

from __future__ import annotations

import itertools
from collections import deque
from collections.abc import Mapping
from datetime import UTC, date, datetime, time, timedelta
from enum import StrEnum
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AfterValidator, AwareDatetime, Field, field_validator, model_validator

from app.tste.domain.base import TsteModel


def _to_utc(value: datetime) -> datetime:
    return value.astimezone(UTC)


# Every time is kept in UTC. Python subtracts two times that share a zone by their wall clocks,
# which is an hour off across a daylight-saving change; in UTC the difference is the real one.
Instant = Annotated[AwareDatetime, AfterValidator(_to_utc)]


class Registration(StrEnum):
    """M01: whether a deliverable is part of this cycle's fixed scope."""

    IN_SCOPE = "in_scope"
    LATE_ADD = "late_add"
    DEFERRED = "deferred"
    CANCELLED = "cancelled"


class Origin(StrEnum):
    """M08: an input that is only assumed never becomes an observed fact downstream."""

    OBSERVED = "observed"
    HYPOTHETICAL = "hypothetical"


class Readiness(StrEnum):
    COVERED = "covered"
    UNKNOWN = "unknown"  # covered only if unconfirmed time is confirmed
    SHORT = "short"


class SearchStatus(StrEnum):
    """M02: what the search did, kept apart from whether the work is covered."""

    NOT_RUN = "not_run"
    INCOMPLETE = "incomplete"  # the search stopped at its budget before trying every choice
    FOUND = "found"
    INFEASIBLE_PROVEN = "infeasible_proven"


class WeekReason(StrEnum):
    """Why a part is not covered. Several can apply at once."""

    NO_SLOT_BEFORE_DUE = "NO_SLOT_BEFORE_DUE"  # no confirmed time it may use before its limit
    CAPACITY_CONFLICT = "CAPACITY_CONFLICT"  # usable time exists but is taken by other parts
    PENDING_SUPPORT = "PENDING_SUPPORT"  # unconfirmed time would cover it
    DEPENDENCY_OPEN = "DEPENDENCY_OPEN"  # a part it requires is not covered


class Part(TsteModel):
    """One piece of required work, such as preparing or reviewing a deliverable."""

    part_id: str = Field(min_length=1)
    role: str = Field(min_length=1)
    minutes: int = Field(gt=0)
    latest: Instant | None = None  # its own limit, if earlier than the deliverable's due
    requires: tuple[str, ...] = ()
    # Done by someone other than whoever does the parts it requires (an independent review).
    independent: bool = False
    # Done by one resource from start to end, never split between people.
    single_assignee: bool = False
    # Done by one resource in one unbroken block, or not at all (implies a single assignee).
    continuous: bool = False


class Item(TsteModel):
    """A deliverable. ``due`` is the original due date and never changes (M01)."""

    item_id: str = Field(min_length=1)
    due: Instant
    revised_due: Instant | None = None
    registration: Registration = Registration.IN_SCOPE
    parts: tuple[Part, ...] = Field(min_length=1)

    @property
    def planning_due(self) -> datetime:
        return self.revised_due or self.due


class Slot(TsteModel):
    """Time a resource offers. ``parts`` are the parts it may be used for (qualification, permission
    and purpose already checked upstream). Unconfirmed time is never counted as covered."""

    slot_id: str = Field(min_length=1)
    resource: str = Field(min_length=1)
    start: Instant
    minutes: int = Field(gt=0)
    parts: tuple[str, ...] = Field(min_length=1)
    confirmed: bool = True
    origin: Origin = Origin.OBSERVED


class ScopeSnapshot(TsteModel):
    """M01: the cycle's scope, fixed at ``as_of``."""

    cycle_id: str = Field(min_length=1)
    as_of: Instant
    decision_by: Instant
    items: tuple[Item, ...] = Field(min_length=1)
    version: int = Field(default=1, ge=1)
    # The most minutes a resource may give within the cycle (a weekly cap), whatever it offers.
    resource_limits: dict[str, int] = Field(default_factory=dict)
    # The most minutes a resource may give on any one calendar day (a peak cap).
    daily_limits: dict[str, int] = Field(default_factory=dict)
    # The business calendar: days are read in this zone, holiday time is never counted, and the
    # version says which calendar the result was computed with.
    zone: str = "Asia/Tokyo"
    holidays: tuple[date, ...] = ()
    calendar_version: str = Field(default="none", min_length=1)

    @field_validator("zone")
    @classmethod
    def _zone_is_known(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(f"unknown time zone: {value}") from exc
        return value

    @model_validator(mode="after")
    def _ids_are_unique_and_requirements_known(self) -> ScopeSnapshot:
        part_ids = [p.part_id for i in self.items for p in i.parts]
        if len(set(part_ids)) != len(part_ids):
            raise ValueError("part ids must be unique within a cycle")
        item_ids = [i.item_id for i in self.items]
        if len(set(item_ids)) != len(item_ids):
            raise ValueError("item ids must be unique within a cycle")
        known = set(part_ids)
        for item in self.items:
            for part in item.parts:
                missing = set(part.requires) - known
                if missing:
                    raise ValueError(f"{part.part_id} requires unknown parts {sorted(missing)}")
        if any(v < 0 for v in (*self.resource_limits.values(), *self.daily_limits.values())):
            raise ValueError("a resource limit cannot be negative")
        cycle = _find_cycle({p.part_id: p.requires for i in self.items for p in i.parts})
        if cycle:
            raise ValueError(f"parts require each other in a circle: {' -> '.join(cycle)}")
        return self


def _find_cycle(requires: Mapping[str, tuple[str, ...]]) -> list[str]:
    """A circle of requirements, if any, found in a fixed order so the message is stable."""
    state: dict[str, int] = {}  # 1 = on the current path, 2 = done
    path: list[str] = []

    def visit(node: str) -> list[str]:
        state[node] = 1
        path.append(node)
        for nxt in sorted(requires.get(node, ())):
            if state.get(nxt) == 1:
                return [*path[path.index(nxt) :], nxt]
            if nxt not in state and (found := visit(nxt)):
                return found
        path.pop()
        state[node] = 2
        return []

    for node in sorted(requires):
        if node not in state and (found := visit(node)):
            return found
    return []


def revise_due(item: Item, revised: datetime) -> Item:
    """Set a revised due date. The original stays, so success is still judged against it."""
    return Item.model_validate({**item.model_dump(), "revised_due": revised})


class PartResult(TsteModel):
    part_id: str
    required: int
    allocated: int
    shortage: int
    reasons: tuple[WeekReason, ...]


class DayMinutes(TsteModel):
    """Minutes of confirmed time one plan gives an item on one business day."""

    day: date
    minutes: int


class ItemResult(TsteModel):
    item_id: str
    readiness: Readiness
    shortage: int  # with confirmed time only
    shortage_if_confirmed: int  # if every unconfirmed slot were confirmed
    parts: tuple[PartResult, ...]
    # Where the confirmed time goes, day by day, in one best plan. Several plans may reach the
    # same shortage; this is the one the fixed order finds, not the only one.
    by_day: tuple[DayMinutes, ...] = ()


class StopReason(StrEnum):
    """Why a search with a shortage left does not claim that no plan exists."""

    CHOICE_BUDGET = "choice_budget"  # not every choice was tried
    HANDOFF_GRANULARITY = "handoff_granularity"  # handoffs were tried only at slot boundaries


class WeekResult(TsteModel):
    cycle_id: str
    scope_version: int
    search: SearchStatus
    stopped_because: StopReason | None = None
    calendar_version: str
    origin: Origin
    total_shortage: int
    # How many choices (who does a single-assignee part, where a continuous block goes, when a
    # required part hands over) were tried, out of how many.
    choices_tried: int
    choices_total: int
    items: tuple[ItemResult, ...]
    # Items outside the fixed scope stay listed so they are not silently dropped (M02).
    not_in_scope: tuple[str, ...]


def _minutes(a: datetime, b: datetime) -> int:
    """Whole minutes from a to b, rounded down so capacity is never overstated."""
    return max(0, int((b - a).total_seconds() // 60))


def _part_limits(scope: ScopeSnapshot) -> dict[str, datetime]:
    limits: dict[str, datetime] = {}
    for item in scope.items:
        for part in item.parts:
            due = item.planning_due
            limits[part.part_id] = min(part.latest, due) if part.latest else due
    return limits


def _earliest(scope: ScopeSnapshot, limits: Mapping[str, datetime]) -> dict[str, datetime | None]:
    # A part that requires others may start only once every part it requires is finished, that
    # is, once each has reached its limit (or the earlier handover time being tried).
    parts = {p.part_id: p for i in scope.items for p in i.parts}
    return {pid: max((limits[r] for r in p.requires), default=None) for pid, p in parts.items()}


class _Flow:
    """Edmonds-Karp on a small graph, with neighbours visited in insertion order (deterministic)."""

    def __init__(self) -> None:
        self.cap: dict[str, dict[str, int]] = {}
        self.days: set[str] = set()

    def ensure(self, *nodes: str) -> None:
        for n in nodes:
            self.cap.setdefault(n, {})

    def add(self, a: str, b: str, c: int) -> None:
        self.cap.setdefault(a, {})
        self.cap.setdefault(b, {})
        self.cap[a][b] = self.cap[a].get(b, 0) + c
        self.cap[b].setdefault(a, 0)

    def run(self, s: str, t: str) -> int:
        total = 0
        while True:
            parent: dict[str, str | None] = {s: None}
            queue = deque([s])
            while queue and t not in parent:
                u = queue.popleft()
                for v, c in self.cap[u].items():
                    if c > 0 and v not in parent:
                        parent[v] = u
                        queue.append(v)
            if t not in parent:
                return total
            path: list[tuple[str, str]] = []
            v = t
            prev = parent[v]
            while prev is not None:
                path.append((prev, v))
                v, prev = prev, parent[prev]
            push = min(self.cap[u][v] for u, v in path)
            for u, v in path:
                self.cap[u][v] -= push
                self.cap[v][u] += push
            total += push


def _starts_after(start: datetime, earliest: datetime | None) -> bool:
    return earliest is None or start >= earliest


def _end(slot: Slot) -> datetime:
    return slot.start + timedelta(minutes=slot.minutes)


DEFAULT_CHOICE_BUDGET = 256

Window = tuple[str, datetime]  # (resource, start) of a continuous part's block


class _Choice(TsteModel):
    pinned: dict[str, str | None] = Field(default_factory=dict)
    windows: dict[str, Window | None] = Field(default_factory=dict)
    handoff: dict[str, datetime] = Field(default_factory=dict)


class _Best(TsteModel):
    got: dict[str, int]
    tried: int
    total: int
    choice: _Choice | None = None


def _options(
    scope: ScopeSnapshot, slots: tuple[Slot, ...], in_scope: tuple[Item, ...]
) -> list[tuple[str, str, list[object]]]:
    """Every free choice, in a fixed order: (kind, part id, options)."""
    parts = [p for i in in_scope for p in i.parts]
    present = {p.part_id for p in parts}
    limits = _part_limits(scope)
    edges = sorted({s.start for s in slots} | {_end(s) for s in slots})
    out: list[tuple[str, str, list[object]]] = []
    for p in sorted(parts, key=lambda p: p.part_id):
        resources = sorted({s.resource for s in slots if p.part_id in s.parts})
        if p.continuous:
            length = timedelta(minutes=p.minutes)
            # A best block can always be slid until one of its ends meets a slot edge.
            starts = {
                (r, at)
                for r in resources
                for e in edges
                for at in (e, e - length)
                if _covered(slots, r, at, at + length)
            }
            out.append(("window", p.part_id, [None, *sorted(starts)]))
        elif p.single_assignee:
            out.append(("pin", p.part_id, [*resources] or [None]))
    required = sorted({r for p in parts for r in p.requires if r in present})
    for r in required:
        # Latest first, so on a tie the plan that relies least on finishing early wins.
        times = sorted({e for e in edges if e < limits[r]} | {limits[r]}, reverse=True)
        out.append(("handoff", r, [*times]))
    return out


def _midnights(lo: datetime, hi: datetime, zone: ZoneInfo) -> list[datetime]:
    """Each local midnight from lo to hi, in UTC (a day is 23 or 25 hours across DST)."""
    out: list[datetime] = []
    day = lo.astimezone(zone).date()
    while True:
        day += timedelta(days=1)
        at = datetime.combine(day, time(), tzinfo=zone).astimezone(UTC)
        if at >= hi:
            return out
        out.append(at)


def _covered(slots: tuple[Slot, ...], resource: str, a: datetime, b: datetime) -> bool:
    """Whether the resource offers every minute from a to b (across adjoining slots)."""
    at = a
    mine = sorted((s for s in slots if s.resource == resource), key=lambda s: s.start)
    for s in mine:
        if s.start <= at < _end(s):
            at = _end(s)
        if at >= b:
            return True
    return at >= b


def _best(
    scope: ScopeSnapshot,
    slots: tuple[Slot, ...],
    in_scope: tuple[Item, ...],
    budget: int,
) -> _Best:
    """The best allocation over every free choice, each solved exactly.

    Choices are tried in a fixed order and the first best one wins, so the answer is
    deterministic. Past ``budget`` choices the search stops and says so.
    """
    options = _options(scope, slots, in_scope)
    total = 1
    for _, _, o in options:
        total *= len(o)
    best: dict[str, int] | None = None
    best_choice: _Choice | None = None
    tried = 0
    for combo in itertools.islice(itertools.product(*(o for _, _, o in options)), budget):
        tried += 1
        choice = _Choice()
        for (kind, pid, _), value in zip(options, combo, strict=True):
            if kind == "pin":
                choice.pinned[pid] = value  # type: ignore[assignment]
            elif kind == "window":
                choice.windows[pid] = value  # type: ignore[assignment]
            else:
                choice.handoff[pid] = value  # type: ignore[assignment]
        got = _allocate(scope, slots, in_scope, choice)
        if got is not None and (best is None or sum(got.values()) > sum(best.values())):
            best, best_choice = got, choice
    if best is None:  # only if the budget ran out before any usable choice
        best = {p.part_id: 0 for i in in_scope for p in i.parts}
    return _Best(got=best, tried=tried, total=total, choice=best_choice)


def _allocate(
    scope: ScopeSnapshot,
    slots: tuple[Slot, ...],
    in_scope: tuple[Item, ...],
    choice: _Choice | None = None,
    spread: dict[str, dict[date, int]] | None = None,
) -> dict[str, int] | None:
    """Minutes each part gets from ``slots`` under one choice; the total is the largest that
    choice allows. None when the choice cannot hold (a continuous block not fully given).

    With ``spread``, it is filled with the minutes each part gets on each business day.
    """
    choice = choice or _Choice()
    zone = ZoneInfo(scope.zone)
    holidays = set(scope.holidays)
    limits = _part_limits(scope)
    for r, at in choice.handoff.items():
        limits[r] = min(limits[r], at)
    earliest = _earliest(scope, limits)
    parts = [p for i in in_scope for p in i.parts]
    wanted = {p.part_id for p in parts}
    by_id = {p.part_id: p for p in parts}
    # Resources an independent part may not use: those offered to the parts it requires.
    barred: dict[str, set[str]] = {
        p.part_id: {s.resource for s in slots for r in p.requires if r in s.parts}
        for p in parts
        if p.independent
    }
    windows = {
        pid: (w[0], w[1], w[1] + timedelta(minutes=by_id[pid].minutes))
        for pid, w in choice.windows.items()
        if w is not None
    }
    # Cut each resource's time at every slot edge, part limit, earliest start, block edge and,
    # where a daily cap applies, midnight, so each piece is wholly usable by a part or not at all.
    cuts: dict[str, set[datetime]] = {}
    for s in slots:
        cuts.setdefault(s.resource, set()).update({s.start, _end(s)})
    marks = {*limits.values(), *(e for e in earliest.values() if e is not None)}
    for _, a, b in windows.values():
        marks |= {a, b}
    flow = _Flow()
    pieces: list[tuple[str, str, date, int]] = []
    for resource in sorted(cuts):
        mine = [s for s in slots if s.resource == resource]
        lo, hi = min(cuts[resource]), max(cuts[resource])
        own = set(cuts[resource]) | {m for m in marks if lo < m < hi}
        if resource in scope.daily_limits or scope.holidays or spread is not None:
            # Cutting at midnight changes no total; it lets each piece belong to one day.
            own |= {m for m in _midnights(lo, hi, zone) if lo < m < hi}
        points = sorted(own)
        tail = "sink"
        if resource in scope.resource_limits:
            tail = f"cap:{resource}"
        for a, b in zip(points, points[1:], strict=False):
            length = _minutes(a, b)
            if length == 0:
                continue
            covering = [s for s in mine if s.start <= a and b <= _end(s)]
            if not covering or a.astimezone(zone).date() in holidays:
                continue
            node = f"r:{resource}:{a.isoformat()}"
            if resource in scope.daily_limits:
                local_day = a.astimezone(zone).date().isoformat()
                day_node = f"d:{resource}:{local_day}"
                flow.add(node, day_node, length)
                if day_node not in flow.days:
                    flow.days.add(day_node)
                    flow.add(day_node, tail, scope.daily_limits[resource])
            else:
                flow.add(node, tail, length)
            users = sorted(
                {
                    pid
                    for s in covering
                    for pid in s.parts
                    if pid in wanted
                    and b <= limits[pid]
                    and _starts_after(a, earliest[pid])
                    and resource not in barred.get(pid, set())
                    and (pid not in choice.pinned or choice.pinned[pid] == resource)
                    and (
                        not by_id[pid].continuous
                        or (
                            pid in windows
                            and windows[pid][0] == resource
                            and windows[pid][1] <= a
                            and b <= windows[pid][2]
                        )
                    )
                }
            )
            for pid in users:
                flow.add(f"p:{pid}", node, length)
                pieces.append((pid, node, a.astimezone(zone).date(), length))
    for resource, limit in sorted(scope.resource_limits.items()):
        if f"cap:{resource}" in flow.cap:
            flow.add(f"cap:{resource}", "sink", limit)
    # Parts that must be whole come first: a placed continuous block, and a required part handed
    # over before its own limit (its dependents start early only if it is really done by then).
    # Flow out of the source never shrinks once given, so they stay whole while the rest is
    # filled as fully as possible.
    original = _part_limits(scope)
    must = {pid for pid in windows} | {
        r for r, at in choice.handoff.items() if r in wanted and at < original[r]
    }
    flow.ensure("src", "sink")
    for pid in sorted(must):
        flow.add("src", f"p:{pid}", by_id[pid].minutes)
    flow.run("src", "sink")
    if any(flow.cap["src"].get(f"p:{pid}", 0) != 0 for pid in must):
        return None
    for p in sorted(parts, key=lambda p: p.part_id):
        if p.part_id not in must:
            flow.add("src", f"p:{p.part_id}", p.minutes)
    flow.run("src", "sink")
    if spread is not None:
        for pid, node, day, length in pieces:
            used = length - flow.cap[f"p:{pid}"][node]
            if used > 0:
                days = spread.setdefault(pid, {})
                days[day] = days.get(day, 0) + used
    return {pid: by_id[pid].minutes - flow.cap["src"].get(f"p:{pid}", 0) for pid in wanted}


def assess_week(
    scope: ScopeSnapshot,
    slots: tuple[Slot, ...],
    *,
    choice_budget: int = DEFAULT_CHOICE_BUDGET,
) -> WeekResult:
    """What the given slots can cover for the fixed scope, and why the rest is not covered."""
    if choice_budget < 1:
        raise ValueError("choice_budget must be at least 1")
    in_scope = tuple(
        i
        for i in sorted(scope.items, key=lambda i: i.item_id)
        if i.registration in (Registration.IN_SCOPE, Registration.LATE_ADD)
    )
    confirmed = tuple(s for s in slots if s.confirmed)
    search = _best(scope, confirmed, in_scope, choice_budget)
    got = search.got
    spread: dict[str, dict[date, int]] = {}
    if search.choice is not None:
        _allocate(scope, confirmed, in_scope, search.choice, spread)
    got_all = _best(scope, slots, in_scope, choice_budget).got
    # A part with no confirmed time it could ever use, even with nothing else competing.
    alone = {
        p.part_id: _best(
            scope, confirmed, (i.model_copy(update={"parts": (p,)}),), choice_budget
        ).got[p.part_id]
        for i in in_scope
        for p in i.parts
    }
    short_parts = {pid for pid, have in got.items() if have < _required(in_scope, pid)}
    items: list[ItemResult] = []
    for item in in_scope:
        results: list[PartResult] = []
        for part in sorted(item.parts, key=lambda p: p.part_id):
            have = got[part.part_id]
            shortage = part.minutes - have
            reasons: list[WeekReason] = []
            if shortage:
                if alone[part.part_id] == 0:
                    reasons.append(WeekReason.NO_SLOT_BEFORE_DUE)
                elif alone[part.part_id] > have:
                    reasons.append(WeekReason.CAPACITY_CONFLICT)
                if got_all[part.part_id] > have:
                    reasons.append(WeekReason.PENDING_SUPPORT)
            if short_parts & set(part.requires):
                reasons.append(WeekReason.DEPENDENCY_OPEN)
            results.append(
                PartResult(
                    part_id=part.part_id,
                    required=part.minutes,
                    allocated=have,
                    shortage=shortage,
                    reasons=tuple(reasons),
                )
            )
        shortage = sum(r.shortage for r in results)
        if_confirmed = sum(p.minutes - got_all[p.part_id] for p in item.parts)
        readiness = (
            Readiness.COVERED
            if shortage == 0
            else Readiness.UNKNOWN
            if if_confirmed == 0
            else Readiness.SHORT
        )
        days: dict[date, int] = {}
        for part in item.parts:
            for day, minutes in spread.get(part.part_id, {}).items():
                days[day] = days.get(day, 0) + minutes
        items.append(
            ItemResult(
                item_id=item.item_id,
                readiness=readiness,
                shortage=shortage,
                shortage_if_confirmed=if_confirmed,
                parts=tuple(results),
                by_day=tuple(DayMinutes(day=d, minutes=m) for d, m in sorted(days.items())),
            )
        )
    total = sum(i.shortage for i in items)
    present = {p.part_id for i in in_scope for p in i.parts}
    dependent_short = any(
        p.minutes > got[p.part_id] and set(p.requires) & present for i in in_scope for p in i.parts
    )
    stopped: StopReason | None = None
    if total and search.tried < search.total:
        stopped = StopReason.CHOICE_BUDGET
    elif total and dependent_short:
        # Handovers were tried only at slot edges; one in the middle of a slot might do better.
        stopped = StopReason.HANDOFF_GRANULARITY
    status = (
        SearchStatus.FOUND
        if total == 0
        else SearchStatus.INCOMPLETE
        if stopped
        else SearchStatus.INFEASIBLE_PROVEN
    )
    return WeekResult(
        cycle_id=scope.cycle_id,
        scope_version=scope.version,
        search=status,
        stopped_because=stopped,
        calendar_version=scope.calendar_version,
        origin=(
            Origin.HYPOTHETICAL
            if any(s.origin is Origin.HYPOTHETICAL for s in slots)
            else Origin.OBSERVED
        ),
        total_shortage=total,
        choices_tried=search.tried,
        choices_total=search.total,
        items=tuple(items),
        not_in_scope=tuple(sorted(i.item_id for i in scope.items if i not in in_scope)),
    )


def _required(items: tuple[Item, ...], part_id: str) -> int:
    return next(p.minutes for i in items for p in i.parts if p.part_id == part_id)
