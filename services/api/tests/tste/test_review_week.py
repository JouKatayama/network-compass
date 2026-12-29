"""The week's review coordination (v10 M01-M03) against the synthetic reference week SYN-2027-W03.

The expected numbers come from the proposal's independent reference check (appendix C), not from
this implementation. All names and resources are fictitious.
"""

import itertools
import random
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError

from app.tste.domain.review_week import (
    Item,
    Origin,
    Part,
    Readiness,
    Registration,
    ScopeSnapshot,
    SearchStatus,
    Slot,
    StopReason,
    WeekReason,
    assess_week,
    revise_due,
)

dt = datetime.fromisoformat

A = Item(
    item_id="A-DESIGN",
    due=dt("2027-01-20T17:00:00+09:00"),
    parts=(
        Part(part_id="A-P", role="prepare", minutes=120, latest=dt("2027-01-19T15:00:00+09:00")),
        Part(part_id="A-R", role="review", minutes=240, requires=("A-P",), independent=True),
    ),
)
B = Item(
    item_id="B-MIGRATE",
    due=dt("2027-01-22T17:00:00+09:00"),
    parts=(Part(part_id="B-R", role="review", minutes=240),),
)
SCOPE = ScopeSnapshot(
    cycle_id="SYN-2027-W03",
    as_of=dt("2027-01-18T09:00:00+09:00"),
    decision_by=dt("2027-01-19T12:00:00+09:00"),
    items=(A, B),
)
WED = Slot(
    slot_id="W",
    resource="shared-01",
    start=dt("2027-01-20T09:00:00+09:00"),
    minutes=240,
    parts=("A-R",),
)
THU = Slot(
    slot_id="T",
    resource="shared-01",
    start=dt("2027-01-21T09:00:00+09:00"),
    minutes=240,
    parts=("B-R",),
)


def local(confirmed: bool) -> Slot:
    return Slot(
        slot_id="local",
        resource="local-01",
        start=dt("2027-01-19T13:00:00+09:00"),
        minutes=120,
        parts=("A-P",),
        confirmed=confirmed,
    )


def support(confirmed: bool) -> Slot:
    return Slot(
        slot_id="support",
        resource="pool-01",
        start=dt("2027-01-19T13:00:00+09:00"),
        minutes=120,
        parts=("A-P",),
        confirmed=confirmed,
    )


def shortages(result) -> tuple[int, int]:  # type: ignore[no-untyped-def]
    by = {i.item_id: i.shortage for i in result.items}
    return by["A-DESIGN"], by["B-MIGRATE"]


def part(result, part_id: str):  # type: ignore[no-untyped-def]
    return next(p for i in result.items for p in i.parts if p.part_id == part_id)


def test_keeping_the_shared_slots_leaves_a_two_hour_preparation_gap_in_a() -> None:
    result = assess_week(SCOPE, (WED, THU))
    assert shortages(result) == (120, 0)
    assert result.search is SearchStatus.INFEASIBLE_PROVEN
    assert part(result, "A-P").reasons == (WeekReason.NO_SLOT_BEFORE_DUE,)
    # The review keeps its Wednesday time, but cannot start without the preparation.
    assert part(result, "A-R").shortage == 0
    assert part(result, "A-R").reasons == (WeekReason.DEPENDENCY_OPEN,)
    assert [i.readiness for i in result.items] == [Readiness.SHORT, Readiness.COVERED]


@pytest.mark.parametrize("offer", [local, support])
def test_unconfirmed_help_is_never_counted_as_covered(offer) -> None:  # type: ignore[no-untyped-def]
    result = assess_week(SCOPE, (WED, THU, offer(False)))
    assert shortages(result) == (120, 0)
    a = result.items[0]
    assert a.readiness is Readiness.UNKNOWN
    assert a.shortage_if_confirmed == 0
    assert WeekReason.PENDING_SUPPORT in part(result, "A-P").reasons


@pytest.mark.parametrize("offer", [local, support])
def test_confirmed_help_covers_both_deliverables(offer) -> None:  # type: ignore[no-untyped-def]
    result = assess_week(SCOPE, (WED, THU, offer(True)))
    assert shortages(result) == (0, 0)
    assert result.search is SearchStatus.FOUND
    assert all(i.readiness is Readiness.COVERED for i in result.items)
    assert all(not p.reasons for i in result.items for p in i.parts)


def test_moving_bs_time_to_a_only_moves_the_shortage_and_stays_hypothetical() -> None:
    shortened = THU.model_copy(update={"minutes": 120})
    moved = Slot(
        slot_id="shift",
        resource="shared-01",
        start=dt("2027-01-19T13:00:00+09:00"),
        minutes=120,
        parts=("A-P",),
        origin=Origin.HYPOTHETICAL,
    )
    # The reference check treats the move as capacity only, and so does this, once the review's
    # independence is set aside: the shortage moves from A to B and the total does not change.
    not_independent = A.model_copy(
        update={"parts": (A.parts[0], A.parts[1].model_copy(update={"independent": False}))}
    )
    scope = SCOPE.model_copy(update={"items": (not_independent, B)})
    result = assess_week(scope, (WED, shortened, moved))
    assert shortages(result) == (0, 120)
    assert result.total_shortage == assess_week(scope, (WED, THU)).total_shortage
    assert result.origin is Origin.HYPOTHETICAL
    # With the review independent, as the fixture says, the expert who prepared may not review
    # A, so the move makes things worse. The reference check does not model this.
    strict = assess_week(SCOPE, (WED, shortened, moved))
    assert strict.total_shortage > result.total_shortage
    assert part(strict, "A-R").reasons == (WeekReason.NO_SLOT_BEFORE_DUE,)


def test_time_after_a_parts_limit_never_counts_for_it() -> None:
    thursday_for_a = THU.model_copy(update={"parts": ("A-R",)})
    result = assess_week(SCOPE, (thursday_for_a,))
    assert part(result, "A-R").allocated == 0


def test_overlapping_slots_of_one_resource_are_not_counted_twice() -> None:
    # Wednesday 09-13 offered to A, and 11-13 of the same time offered to B as another role.
    overlap = Slot(
        slot_id="W2",
        resource="shared-01",
        start=dt("2027-01-20T11:00:00+09:00"),
        minutes=120,
        parts=("B-R",),
    )
    result = assess_week(SCOPE, (WED, overlap))
    used = part(result, "A-R").allocated + part(result, "B-R").allocated
    assert used == 240


def test_an_independent_review_may_not_use_whoever_prepared() -> None:
    same_person = Slot(
        slot_id="self",
        resource="shared-01",
        start=dt("2027-01-19T13:00:00+09:00"),
        minutes=120,
        parts=("A-P",),
    )
    result = assess_week(SCOPE, (WED, THU, same_person))
    assert part(result, "A-P").shortage == 0
    assert part(result, "A-R").shortage == 240
    assert part(result, "A-R").reasons == (WeekReason.NO_SLOT_BEFORE_DUE,)


def test_a_revised_due_date_keeps_the_original() -> None:
    later = revise_due(A, dt("2027-01-22T17:00:00+09:00"))
    assert later.due == A.due
    assert later.planning_due == dt("2027-01-22T17:00:00+09:00")


def test_items_outside_the_fixed_scope_stay_listed() -> None:
    deferred = B.model_copy(update={"registration": Registration.DEFERRED})
    scope = SCOPE.model_copy(update={"items": (A, deferred)})
    result = assess_week(scope, (WED, THU, local(True)))
    assert [i.item_id for i in result.items] == ["A-DESIGN"]
    assert result.not_in_scope == ("B-MIGRATE",)


def test_a_scope_refuses_unknown_requirements_and_duplicate_parts() -> None:
    with pytest.raises(ValidationError):
        ScopeSnapshot(
            cycle_id="x",
            as_of=SCOPE.as_of,
            decision_by=SCOPE.decision_by,
            items=(
                Item(
                    item_id="i",
                    due=A.due,
                    parts=(Part(part_id="p", role="r", minutes=60, requires=("nope",)),),
                ),
            ),
        )
    with pytest.raises(ValidationError):
        ScopeSnapshot(
            cycle_id="x",
            as_of=SCOPE.as_of,
            decision_by=SCOPE.decision_by,
            items=(A, A),
        )


def test_naive_times_and_empty_slots_are_refused() -> None:
    with pytest.raises(ValidationError):
        Slot(slot_id="s", resource="r", start=datetime(2027, 1, 20, 9), minutes=60, parts=("p",))
    with pytest.raises(ValidationError):
        Slot(slot_id="s", resource="r", start=WED.start, minutes=0, parts=("p",))


def test_parts_that_require_each_other_in_a_circle_are_refused() -> None:
    loop = Item(
        item_id="L",
        due=A.due,
        parts=(
            Part(part_id="x", role="r", minutes=60, requires=("y",)),
            Part(part_id="y", role="r", minutes=60, requires=("x",)),
        ),
    )
    with pytest.raises(ValidationError, match="x -> y -> x"):
        ScopeSnapshot(cycle_id="x", as_of=SCOPE.as_of, decision_by=SCOPE.decision_by, items=(loop,))


def _two_halves(single: bool) -> tuple[ScopeSnapshot, tuple[Slot, ...]]:
    item = Item(
        item_id="H",
        due=A.due,
        parts=(Part(part_id="h", role="review", minutes=240, single_assignee=single),),
    )
    halves = tuple(
        Slot(
            slot_id=f"h{n}",
            resource=f"expert-{n}",
            start=dt("2027-01-19T09:00:00+09:00"),
            minutes=120,
            parts=("h",),
        )
        for n in (1, 2)
    )
    scope = ScopeSnapshot(
        cycle_id="H", as_of=SCOPE.as_of, decision_by=SCOPE.decision_by, items=(item,)
    )
    return scope, halves


def test_a_single_assignee_part_is_never_split_between_people() -> None:
    assert assess_week(*_two_halves(single=False)).total_shortage == 0
    result = assess_week(*_two_halves(single=True))
    assert result.total_shortage == 120
    assert result.search is SearchStatus.INFEASIBLE_PROVEN
    assert (result.choices_tried, result.choices_total) == (2, 2)


def test_a_resource_never_gives_more_than_its_limit_in_the_cycle() -> None:
    capped = SCOPE.model_copy(update={"resource_limits": {"shared-01": 240}})
    result = assess_week(capped, (WED, THU, local(True)))
    assert result.total_shortage == 240
    assert part(result, "A-R").allocated + part(result, "B-R").allocated == 240


def test_a_search_cut_short_says_so_instead_of_claiming_infeasible() -> None:
    items = tuple(
        Item(
            item_id=f"I{n}",
            due=A.due,
            parts=(Part(part_id=f"p{n}", role="review", minutes=240, single_assignee=True),),
        )
        for n in range(3)
    )
    slots = tuple(
        Slot(
            slot_id=f"s{n}{r}",
            resource=f"expert-{r}",
            start=dt("2027-01-19T09:00:00+09:00"),
            minutes=120,
            parts=(f"p{n}",),
        )
        for n in range(3)
        for r in (1, 2)
    )
    scope = ScopeSnapshot(
        cycle_id="B", as_of=SCOPE.as_of, decision_by=SCOPE.decision_by, items=items
    )
    cut = assess_week(scope, slots, choice_budget=2)
    assert cut.search is SearchStatus.INCOMPLETE
    assert (cut.choices_tried, cut.choices_total) == (2, 8)
    full = assess_week(scope, slots)
    assert full.search is SearchStatus.INFEASIBLE_PROVEN
    assert (full.choices_tried, full.choices_total) == (8, 8)


def _expert(slot_id: str, start: str, minutes: int, parts: tuple[str, ...]) -> Slot:
    return Slot(slot_id=slot_id, resource="expert-1", start=dt(start), minutes=minutes, parts=parts)


def _one(part: Part, **scope: object) -> ScopeSnapshot:
    item = Item(item_id="C", due=dt("2027-01-22T17:00:00+09:00"), parts=(part,))
    return ScopeSnapshot(
        cycle_id="C",
        as_of=SCOPE.as_of,
        decision_by=SCOPE.decision_by,
        items=(item,),
        **scope,  # type: ignore[arg-type]
    )


def test_a_continuous_part_gets_one_unbroken_block_or_nothing() -> None:
    review = Part(part_id="c", role="review", minutes=240, continuous=True)
    adjoining = (
        _expert("a", "2027-01-20T09:00:00+09:00", 120, ("c",)),
        _expert("b", "2027-01-20T11:00:00+09:00", 120, ("c",)),
    )
    assert assess_week(_one(review), adjoining).total_shortage == 0
    apart = (
        _expert("a", "2027-01-20T09:00:00+09:00", 120, ("c",)),
        _expert("b", "2027-01-20T14:00:00+09:00", 120, ("c",)),
    )
    broken = assess_week(_one(review), apart)
    assert part(broken, "c").allocated == 0
    assert broken.search is SearchStatus.INFEASIBLE_PROVEN
    split = review.model_copy(update={"continuous": False})
    assert assess_week(_one(split), apart).total_shortage == 0


def test_a_resource_never_gives_more_than_its_daily_peak() -> None:
    capped = SCOPE.model_copy(update={"daily_limits": {"shared-01": 120}})
    result = assess_week(capped, (WED, THU, local(True)))
    assert part(result, "A-R").allocated == 120
    assert part(result, "B-R").allocated == 120


def test_one_resource_never_does_two_parts_at_the_same_time() -> None:
    both = (_expert("w", "2027-01-20T09:00:00+09:00", 240, ("x", "y")),)
    items = (
        Item(
            item_id="X",
            due=A.due,
            parts=(Part(part_id="x", role="review", minutes=240),),
        ),
        Item(
            item_id="Y",
            due=A.due,
            parts=(Part(part_id="y", role="review", minutes=240),),
        ),
    )
    scope = ScopeSnapshot(
        cycle_id="XY", as_of=SCOPE.as_of, decision_by=SCOPE.decision_by, items=items
    )
    result = assess_week(scope, both)
    assert part(result, "x").allocated + part(result, "y").allocated == 240


def _early() -> tuple[ScopeSnapshot, tuple[Slot, ...]]:
    item = Item(
        item_id="E",
        due=dt("2027-01-20T17:00:00+09:00"),
        parts=(
            Part(
                part_id="prep",
                role="prepare",
                minutes=120,
                latest=dt("2027-01-19T15:00:00+09:00"),
            ),
            Part(part_id="rev", role="review", minutes=240, requires=("prep",)),
        ),
    )
    slots = (
        Slot(
            slot_id="p",
            resource="local-01",
            start=dt("2027-01-18T09:00:00+09:00"),
            minutes=120,
            parts=("prep",),
        ),
        Slot(
            slot_id="r",
            resource="expert-1",
            start=dt("2027-01-18T13:00:00+09:00"),
            minutes=240,
            parts=("rev",),
        ),
    )
    scope = ScopeSnapshot(
        cycle_id="E", as_of=SCOPE.as_of, decision_by=SCOPE.decision_by, items=(item,)
    )
    return scope, slots


def test_work_may_start_once_what_it_requires_is_really_done() -> None:
    # Preparation can be done on Monday morning, so the Monday afternoon review may use it,
    # though the preparation's own limit is Tuesday 15:00.
    result = assess_week(*_early())
    assert result.total_shortage == 0
    assert result.search is SearchStatus.FOUND


def test_an_early_handover_never_counts_when_the_required_work_is_not_done() -> None:
    scope, slots = _early()
    # The preparation slot is too short to finish it, so the review cannot start on Monday.
    short = (slots[0].model_copy(update={"minutes": 60}), slots[1])
    result = assess_week(scope, short)
    assert part(result, "rev").allocated == 0
    assert WeekReason.DEPENDENCY_OPEN in part(result, "rev").reasons
    # Handovers are tried only at slot edges, so this does not claim that no plan exists.
    assert result.search is SearchStatus.INCOMPLETE
    assert result.stopped_because is StopReason.HANDOFF_GRANULARITY


def test_times_are_kept_in_utc() -> None:
    assert A.due.tzinfo is UTC
    assert A.due == dt("2027-01-20T08:00:00+00:00")
    assert revise_due(A, dt("2027-01-22T17:00:00+09:00")).revised_due.tzinfo is UTC  # type: ignore[union-attr]


def test_a_daylight_saving_change_counts_real_minutes_not_wall_clock_ones() -> None:
    # In New York the clocks go forward at 02:00 on 2027-03-14, so 23:00 to 05:00 is five hours.
    ny = ZoneInfo("America/New_York")
    night = Part(part_id="n", role="review", minutes=360)
    item = Item(item_id="N", due=datetime(2027, 3, 14, 5, 0, tzinfo=ny), parts=(night,))
    scope = ScopeSnapshot(
        cycle_id="DST",
        as_of=datetime(2027, 3, 13, 9, 0, tzinfo=ny),
        decision_by=datetime(2027, 3, 13, 9, 0, tzinfo=ny),
        items=(item,),
        zone="America/New_York",
    )
    slot = Slot(
        slot_id="s",
        resource="r",
        start=datetime(2027, 3, 13, 23, 0, tzinfo=ny),
        minutes=360,
        parts=("n",),
    )
    assert part(assess_week(scope, (slot,)), "n").allocated == 300


def test_holiday_time_is_never_counted_and_the_calendar_version_is_kept() -> None:
    holiday = SCOPE.model_copy(
        update={"holidays": (date(2027, 1, 20),), "calendar_version": "SYN-JP-2027.1"}
    )
    result = assess_week(holiday, (WED, THU, local(True)))
    assert part(result, "A-R").allocated == 0
    assert part(result, "A-R").reasons == (WeekReason.NO_SLOT_BEFORE_DUE,)
    assert result.calendar_version == "SYN-JP-2027.1"


def test_an_unknown_time_zone_is_refused() -> None:
    with pytest.raises(ValidationError, match="unknown time zone"):
        ScopeSnapshot(
            cycle_id="x",
            as_of=SCOPE.as_of,
            decision_by=SCOPE.decision_by,
            items=(A,),
            zone="Mars/Olympus",
        )


def _brute_force(scope: ScopeSnapshot, slots: tuple[Slot, ...]) -> int:
    """Most minutes any assignment of whole hours can cover (no requirements or independence),
    honouring single assignees, continuous blocks and resource and daily limits."""
    limits = {p.part_id: i.due for i in scope.items for p in i.parts}
    need = {p.part_id: p.minutes for i in scope.items for p in i.parts}
    single = {p.part_id for i in scope.items for p in i.parts if p.single_assignee}
    continuous = {p.part_id for i in scope.items for p in i.parts if p.continuous}
    units: dict[tuple[str, datetime], set[str]] = {}
    for s in slots:
        for h in range(s.minutes // 60):
            start = s.start + timedelta(hours=h)
            ok = {pid for pid in s.parts if start + timedelta(hours=1) <= limits[pid]}
            units.setdefault((s.resource, start), set()).update(ok)
    keys = sorted(units)
    choices = [[None, *sorted(units[k])] for k in keys]
    best = 0
    for pick in itertools.product(*choices):
        got = {pid: 0 for pid in need}
        used: dict[str, int] = {}
        daily: dict[tuple[str, object], int] = {}
        hours: dict[str, list[tuple[str, datetime]]] = {}
        for key, pid in zip(keys, pick, strict=True):
            if pid is not None:
                got[pid] += 60
                used[key[0]] = used.get(key[0], 0) + 60
                day = (key[0], key[1].astimezone(ZoneInfo(scope.zone)).date())
                daily[day] = daily.get(day, 0) + 60
                hours.setdefault(pid, []).append(key)
        if any(len({r for r, _ in hours.get(pid, [])}) > 1 for pid in single | continuous):
            continue
        if any(used.get(r, 0) > cap for r, cap in scope.resource_limits.items()):
            continue
        if any(v > scope.daily_limits.get(r, v) for (r, _), v in daily.items()):
            continue
        if any(got[pid] not in (0, need[pid]) for pid in continuous):
            continue
        if any(
            hs and (max(h for _, h in hs) - min(h for _, h in hs)) != timedelta(hours=len(hs) - 1)
            for pid in continuous
            for hs in [hours.get(pid, [])]
        ):
            continue
        best = max(best, sum(min(need[pid], got[pid]) for pid in need))
    return best


@pytest.mark.parametrize("seed", range(80))
def test_the_allocation_matches_an_exhaustive_search_on_small_weeks(seed: int) -> None:
    rng = random.Random(seed)
    monday = dt("2027-01-18T09:00:00+09:00")
    items = tuple(
        Item(
            item_id=f"I{n}",
            due=monday + timedelta(days=rng.randint(1, 4), hours=8),
            parts=tuple(
                Part(
                    part_id=f"I{n}P{k}",
                    role="review",
                    minutes=60 * rng.randint(1, 3),
                    single_assignee=rng.random() < 0.3,
                    continuous=rng.random() < 0.2,
                )
                for k in range(rng.randint(1, 2))
            ),
        )
        for n in range(rng.randint(1, 3))
    )
    part_ids = [p.part_id for i in items for p in i.parts]
    slots = tuple(
        Slot(
            slot_id=f"S{n}",
            resource=f"res-{rng.randint(1, 2)}",
            start=monday + timedelta(days=rng.randint(0, 4), hours=rng.randint(0, 2)),
            minutes=60 * rng.randint(1, 2),
            parts=tuple(sorted(rng.sample(part_ids, rng.randint(1, len(part_ids))))),
        )
        for n in range(rng.randint(1, 4))
    )
    caps = {"res-1": 60 * rng.randint(1, 3)} if rng.random() < 0.3 else {}
    peaks = {"res-2": 60 * rng.randint(1, 2)} if rng.random() < 0.3 else {}
    scope = ScopeSnapshot(
        cycle_id=f"SYN-RANDOM-{seed}",
        as_of=monday,
        decision_by=monday,
        items=items,
        resource_limits=caps,
        daily_limits=peaks,
    )
    result = assess_week(scope, slots)
    required = sum(p.minutes for i in items for p in i.parts)
    assert required - result.total_shortage == _brute_force(scope, slots)
    # The same input gives the same answer, part by part.
    assert assess_week(scope, slots) == result
    # The day-by-day view of the plan adds up to what each item gets, never more.
    need = {i.item_id: sum(p.minutes for p in i.parts) for i in items}
    for item in result.items:
        assert sum(d.minutes for d in item.by_day) == need[item.item_id] - item.shortage


def test_the_reference_week_shows_where_the_confirmed_time_goes_day_by_day() -> None:
    result = assess_week(SCOPE, (WED, THU))
    days = {i.item_id: [(d.day, d.minutes) for d in i.by_day] for i in result.items}
    # A's review is on Wednesday, B's on Thursday; A's preparation has no time at all.
    assert days == {
        "A-DESIGN": [(date(2027, 1, 20), 240)],
        "B-MIGRATE": [(date(2027, 1, 21), 240)],
    }


def test_unconfirmed_time_never_shows_in_the_days() -> None:
    result = assess_week(SCOPE, (WED, THU, local(confirmed=False)))
    a = next(i for i in result.items if i.item_id == "A-DESIGN")
    assert [(d.day, d.minutes) for d in a.by_day] == [(date(2027, 1, 20), 240)]


def test_a_slot_across_midnight_is_split_between_the_two_business_days() -> None:
    late = Slot(
        slot_id="late",
        resource="shared-01",
        start=dt("2027-01-21T23:00:00+09:00"),
        minutes=120,
        parts=("B-R",),
    )
    result = assess_week(SCOPE, (late,))
    b = next(i for i in result.items if i.item_id == "B-MIGRATE")
    assert [(d.day, d.minutes) for d in b.by_day] == [
        (date(2027, 1, 21), 60),
        (date(2027, 1, 22), 60),
    ]
