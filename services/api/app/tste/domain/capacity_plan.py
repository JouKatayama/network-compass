"""UI-29: one scenario's weekly demand against the hours people are permitted to work.

Everything here is a total over a week or a figure for a role. Nothing is said about one person:
no utilisation per person, no "overloaded" label, no absence and no reason for it. A person is
counted once in a week however many roles they hold. A person whose permitted hours are not on
record is "unmeasured": that is neither zero nor unlimited, so a week that would only be a peak
because of them is "unknown", not a peak (HC-T4). The adjustment candidates are fixed templates
pointing at roles and weeks; they carry no numbers and decide nothing (HC-T5).
"""

from datetime import date, timedelta
from typing import Literal

from app.tste.domain.base import TsteModel
from app.tste.domain.dataset import TsteDataset
from app.tste.domain.enums import AcceptanceStatus
from app.tste.domain.models import CapacityWindow, Period, RoleRequirement
from app.tste.domain.scenario import Scenario

WeekState = Literal["within", "peak", "unknown"]
CandidateKind = Literal["shift_timing", "split_review", "accepted_support"]

CANDIDATE_KINDS: tuple[CandidateKind, ...] = ("shift_timing", "split_review", "accepted_support")
MAX_WEEKS = 60


class WeekLoad(TsteModel):
    week_start: date
    week_end: date
    demand_hours: float
    """What the roles active this week ask for, assigned or not."""
    permitted_hours: float
    """What the assigned people are permitted to work this week, each person counted once."""
    unmeasured_people: int
    """Assigned people whose permitted hours this week are not on record."""
    unassigned_roles: int
    state: WeekState


class RoleLoad(TsteModel):
    role_id: str
    role_title: str
    period: Period
    demand_hours_per_week: float
    allocated_hours_per_week: float | None
    """None when nobody is assigned to the role in this scenario."""
    support_confirmed_hours: float
    support_pending_hours: float


class AdjustmentCandidate(TsteModel):
    week_start: date
    role_ids: tuple[str, ...]
    kinds: tuple[CandidateKind, ...] = CANDIDATE_KINDS


class CapacityPlan(TsteModel):
    scenario_id: str
    weeks: tuple[WeekLoad, ...]
    roles: tuple[RoleLoad, ...]
    candidates: tuple[AdjustmentCandidate, ...]
    peak_weeks: int
    unknown_weeks: int


def _weeks(period: Period) -> list[Period]:
    found: list[Period] = []
    start = period.start
    while start <= period.end and len(found) < MAX_WEEKS:
        end = min(start + timedelta(days=6), period.end)
        found.append(Period(start=start, end=end))
        start += timedelta(days=7)
    return found


def _window_for(
    windows: list[CapacityWindow], person_id: str, week: Period
) -> CapacityWindow | None:
    return next(
        (w for w in windows if w.person_id == person_id and w.period.overlaps(week)),
        None,
    )


def capacity_plan(dataset: TsteDataset, scenario: Scenario, period: Period) -> CapacityPlan:
    roles: dict[str, RoleRequirement] = {r.role_id: r for r in dataset.roles}
    project_roles = [r for r in dataset.roles if r.period.overlaps(period)]
    assignments = [a for a in scenario.proposal.assignments if a.role_id in roles]
    windows = sorted(dataset.capacity, key=lambda c: c.capacity_id)

    weeks: list[WeekLoad] = []
    candidates: list[AdjustmentCandidate] = []
    for week in _weeks(period):
        active = [r for r in project_roles if r.period.overlaps(week)]
        active_ids = {r.role_id for r in active}
        people = sorted({a.person_id for a in assignments if a.role_id in active_ids})
        assigned_roles = {a.role_id for a in assignments}
        permitted = 0.0
        unmeasured = 0
        for person_id in people:
            window = _window_for(windows, person_id, week)
            if window is None:
                unmeasured += 1
            else:
                permitted += window.available_hours_per_week
        demand = sum(r.capacity_hours_per_week for r in active)
        state: WeekState = "within"
        if demand > permitted:
            state = "unknown" if unmeasured else "peak"
        weeks.append(
            WeekLoad(
                week_start=week.start,
                week_end=week.end,
                demand_hours=round(demand, 2),
                permitted_hours=round(permitted, 2),
                unmeasured_people=unmeasured,
                unassigned_roles=sum(1 for r in active if r.role_id not in assigned_roles),
                state=state,
            )
        )
        if state == "peak":
            candidates.append(
                AdjustmentCandidate(week_start=week.start, role_ids=tuple(sorted(active_ids)))
            )

    role_loads: list[RoleLoad] = []
    for role in sorted(project_roles, key=lambda r: (r.period.start, r.role_id)):
        mine = [a for a in assignments if a.role_id == role.role_id]
        allocated = (
            sum(a.hours_per_week or role.capacity_hours_per_week for a in mine) if mine else None
        )
        support = [s for s in scenario.support_plan if s.role_id == role.role_id]
        role_loads.append(
            RoleLoad(
                role_id=role.role_id,
                role_title=role.title,
                period=role.period,
                demand_hours_per_week=role.capacity_hours_per_week,
                allocated_hours_per_week=allocated,
                support_confirmed_hours=sum(
                    s.hours_per_week
                    for s in support
                    if s.acceptance_status is AcceptanceStatus.ACCEPTED
                ),
                support_pending_hours=sum(
                    s.hours_per_week
                    for s in support
                    if s.acceptance_status is AcceptanceStatus.PENDING
                ),
            )
        )

    return CapacityPlan(
        scenario_id=scenario.scenario_id,
        weeks=tuple(weeks),
        roles=tuple(role_loads),
        candidates=tuple(candidates),
        peak_weeks=sum(1 for w in weeks if w.state == "peak"),
        unknown_weeks=sum(1 for w in weeks if w.state == "unknown"),
    )
