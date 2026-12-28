"""The week's review coordination, as pure functions (v10 proposal M01-M03, stage 1).

Nothing here is stored, exposed by the API or shown on a screen yet: it is the calculation a
review-cycle feature would need, tested against the synthetic reference week SYN-2027-W03. Adding
storage, endpoints or a switch for it needs approval first (docs/redesign-v10/00_g0_collation.md).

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
from datetime import datetime, timedelta
from enum import StrEnum

from pydantic import AwareDatetime, Field, model_validator

from app.tste.domain.base import TsteModel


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
    latest: AwareDatetime | None = None  # its own limit, if earlier than the deliverable's due
    requires: tuple[str, ...] = ()
    # Done by someone other than whoever does the parts it requires (an independent review).
    independent: bool = False
    # Done by one resource from start to end, never split between people.
    single_assignee: bool = False


class Item(TsteModel):
    """A deliverable. ``due`` is the original due date and never changes (M01)."""

    item_id: str = Field(min_length=1)
    due: AwareDatetime
    revised_due: AwareDatetime | None = None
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
    start: AwareDatetime
    minutes: int = Field(gt=0)
    parts: tuple[str, ...] = Field(min_length=1)
    confirmed: bool = True
    origin: Origin = Origin.OBSERVED


class ScopeSnapshot(TsteModel):
    """M01: the cycle's scope, fixed at ``as_of``."""

    cycle_id: str = Field(min_length=1)
    as_of: AwareDatetime
    decision_by: AwareDatetime
    items: tuple[Item, ...] = Field(min_length=1)
    version: int = Field(default=1, ge=1)
    # The most minutes a resource may give within the cycle (a weekly cap), whatever it offers.
    resource_limits: dict[str, int] = Field(default_factory=dict)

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
        if any(v < 0 for v in self.resource_limits.values()):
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
    return item.model_copy(update={"revised_due": revised})


class PartResult(TsteModel):
    part_id: str
    required: int
    allocated: int
    shortage: int
    reasons: tuple[WeekReason, ...]


class ItemResult(TsteModel):
    item_id: str
    readiness: Readiness
    shortage: int  # with confirmed time only
    shortage_if_confirmed: int  # if every unconfirmed slot were confirmed
    parts: tuple[PartResult, ...]


class WeekResult(TsteModel):
    cycle_id: str
    scope_version: int
    search: SearchStatus
    origin: Origin
    total_shortage: int
    # How many choices of who does each single-assignee part were tried, out of how many.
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


def _earliest(scope: ScopeSnapshot, limits: dict[str, datetime]) -> dict[str, datetime | None]:
    # Conservative ordering: a part that requires others may start only once every part it
    # requires has reached its limit, so a plan never relies on work finishing early.
    parts = {p.part_id: p for i in scope.items for p in i.parts}
    return {pid: max((limits[r] for r in p.requires), default=None) for pid, p in parts.items()}


class _Flow:
    """Edmonds-Karp on a small graph, with neighbours visited in insertion order (deterministic)."""

    def __init__(self) -> None:
        self.cap: dict[str, dict[str, int]] = {}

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


DEFAULT_CHOICE_BUDGET = 256


class _Best(TsteModel):
    got: dict[str, int]
    tried: int
    total: int


def _best(
    scope: ScopeSnapshot,
    slots: tuple[Slot, ...],
    in_scope: tuple[Item, ...],
    budget: int,
) -> _Best:
    """The best allocation over every choice of resource for single-assignee parts.

    Each choice is solved exactly; the choices are tried in a fixed order and the first best one
    wins, so the answer is deterministic. Past ``budget`` choices the search stops and says so.
    """
    singles = sorted(p.part_id for i in in_scope for p in i.parts if p.single_assignee)
    options: list[list[str | None]] = [
        [*sorted({s.resource for s in slots if pid in s.parts})] or [None] for pid in singles
    ]
    total = 1
    for o in options:
        total *= len(o)
    best: dict[str, int] | None = None
    tried = 0
    for choice in itertools.islice(itertools.product(*options), budget):
        tried += 1
        got = _allocate(scope, slots, in_scope, dict(zip(singles, choice, strict=True)))
        if best is None or sum(got.values()) > sum(best.values()):
            best = got
    assert best is not None  # product of non-empty options always yields one choice
    return _Best(got=best, tried=tried, total=total)


def _allocate(
    scope: ScopeSnapshot,
    slots: tuple[Slot, ...],
    in_scope: tuple[Item, ...],
    pinned: Mapping[str, str | None] | None = None,
) -> dict[str, int]:
    """Minutes each part gets from ``slots``; the total is the largest any plan can reach.

    ``pinned`` names the one resource a single-assignee part may use (None: no resource).
    """
    pinned = pinned or {}
    limits = _part_limits(scope)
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
    # Cut each resource's time at every slot edge and every part limit/earliest start, so each
    # piece is either wholly usable by a part or not at all.
    cuts: dict[str, set[datetime]] = {}
    for s in slots:
        cuts.setdefault(s.resource, set()).update({s.start, s.start + timedelta(minutes=s.minutes)})
    marks = {*limits.values(), *(e for e in earliest.values() if e is not None)}
    flow = _Flow()
    for p in parts:
        flow.add("src", f"p:{p.part_id}", p.minutes)
    for resource in sorted(cuts):
        mine = [s for s in slots if s.resource == resource]
        lo, hi = min(cuts[resource]), max(cuts[resource])
        points = sorted(cuts[resource] | {m for m in marks if lo < m < hi})
        for a, b in zip(points, points[1:], strict=False):
            length = _minutes(a, b)
            if length == 0:
                continue
            covering = [s for s in mine if s.start <= a and _minutes(s.start, b) <= s.minutes]
            if not covering:
                continue
            node = f"r:{resource}:{a.isoformat()}"
            if resource in scope.resource_limits:
                flow.add(node, f"cap:{resource}", length)
            else:
                flow.add(node, "sink", length)
            users = sorted(
                {
                    pid
                    for s in covering
                    for pid in s.parts
                    if pid in wanted
                    and b <= limits[pid]
                    and _starts_after(a, earliest[pid])
                    and resource not in barred.get(pid, set())
                    and (pid not in pinned or pinned[pid] == resource)
                }
            )
            for pid in users:
                flow.add(f"p:{pid}", node, length)
    for resource, limit in sorted(scope.resource_limits.items()):
        if f"cap:{resource}" in flow.cap:
            flow.add(f"cap:{resource}", "sink", limit)
    flow.run("src", "sink")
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
        items.append(
            ItemResult(
                item_id=item.item_id,
                readiness=readiness,
                shortage=shortage,
                shortage_if_confirmed=if_confirmed,
                parts=tuple(results),
            )
        )
    total = sum(i.shortage for i in items)
    status = (
        SearchStatus.FOUND
        if total == 0
        else SearchStatus.INFEASIBLE_PROVEN
        if search.tried == search.total
        else SearchStatus.INCOMPLETE
    )
    return WeekResult(
        cycle_id=scope.cycle_id,
        scope_version=scope.version,
        search=status,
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
