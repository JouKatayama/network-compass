from collections import Counter
from datetime import date
from itertools import combinations

from app.tste.domain.dataset import TsteDataset
from app.tste.domain.enums import AcceptanceStatus, Purpose, Severity
from app.tste.domain.evaluation import Evaluation, SkillCoverageStatus
from app.tste.domain.models import CapacityWindow, RoleRequirement, SupportRequest, WorkContext
from app.tste.domain.proposal import TeamProposal
from app.tste.domain.scenario import ObjectiveMetrics

_SUPPORTED = {SkillCoverageStatus.MET, SkillCoverageStatus.SUPPORTED_STRETCH}


def covering_window(
    dataset: TsteDataset, person_id: str, role: RoleRequirement
) -> CapacityWindow | None:
    windows = sorted(
        (c for c in dataset.capacity if c.person_id == person_id), key=lambda c: c.capacity_id
    )
    for window in windows:
        if window.period.start <= role.period.start and window.period.end >= role.period.end:
            return window
    return windows[0] if windows else None


def _core_interval_utc(context: WorkContext) -> tuple[float, float]:
    return (
        context.core_hours_start - context.utc_offset_hours,
        context.core_hours_end - context.utc_offset_hours,
    )


def _overlap_hours(first: WorkContext, second: WorkContext) -> float:
    (s1, e1), (s2, e2) = _core_interval_utc(first), _core_interval_utc(second)
    return max(0.0, min(e1, e2) - max(s1, s2))


def compute_metrics(
    dataset: TsteDataset,
    proposal: TeamProposal,
    requests: tuple[SupportRequest, ...],
    evaluation: Evaluation,
    as_of: date,
) -> ObjectiveMetrics:
    roles = {r.role_id: r for r in dataset.roles}
    offers = {o.offer_id: o for o in dataset.support_offers}
    assigned = {a.role_id: a for a in proposal.assignments}
    critical = [r for r in dataset.roles if r.is_critical]

    hard_skill_total = hard_skill_ok = 0
    for coverage in evaluation.coverage:
        if coverage.assignee_id is None:
            continue
        for skill in coverage.skills:
            if skill.severity is Severity.HARD:
                hard_skill_total += 1
                hard_skill_ok += skill.status in _SUPPORTED

    def concurrent(person_id: str, role: RoleRequirement) -> float:
        return sum(
            (a.hours_per_week or roles[a.role_id].capacity_hours_per_week)
            for a in proposal.assignments
            if a.person_id == person_id and roles[a.role_id].period.overlaps(role.period)
        )

    peak = 0.0
    for assignment in proposal.assignments:
        role = roles[assignment.role_id]
        window = covering_window(dataset, assignment.person_id, role)
        if window is not None and window.available_hours_per_week > 0:
            peak = max(
                peak, concurrent(assignment.person_id, role) / window.available_hours_per_week
            )

    role_counts = Counter(a.person_id for a in proposal.assignments)

    contexts: dict[str, WorkContext] = {}
    for assignment in proposal.assignments:
        window = covering_window(dataset, assignment.person_id, roles[assignment.role_id])
        if window is not None:
            contexts.setdefault(assignment.person_id, window.work_context)

    cross = 0
    for task in dataset.tasks:
        if task.role_id not in assigned:
            continue
        for dependency in task.dependency_ids:
            upstream = next((t for t in dataset.tasks if t.task_id == dependency), None)
            if upstream is None or upstream.role_id not in assigned:
                continue
            first = contexts.get(assigned[task.role_id].person_id)
            second = contexts.get(assigned[upstream.role_id].person_id)
            if first and second and first.location != second.location:
                cross += 1

    overlaps = [_overlap_hours(a, b) for a, b in combinations(contexts.values(), 2)]
    wishes = sum(
        1
        for p in dataset.preferences
        if p.stretch_skill_ids and p.is_usable_for(Purpose.SCENARIO_COMPARISON, as_of)
    )
    pending_hours = sum(
        r.hours_per_week
        for r in requests
        if r.role_id in assigned
        and r.acceptance_status is AcceptanceStatus.PENDING
        and offers[r.offer_id].is_usable(as_of)
    )
    return ObjectiveMetrics(
        critical_role_coverage=(
            1.0
            if not critical
            else round(1 - len(evaluation.unfilled_critical_role_ids) / len(critical), 4)
        ),
        verified_skill_coverage=(
            round(hard_skill_ok / hard_skill_total, 4) if hard_skill_total else 0.0
        ),
        unconfirmed_items=evaluation.counts.pending_confirmation
        + evaluation.counts.requires_approval,
        peak_utilization=round(peak, 4),
        multi_role_people=sum(1 for n in role_counts.values() if n > 1),
        stretch_roles=sum(1 for a in proposal.assignments if a.is_stretch),
        disclosed_stretch_wishes=wishes,
        support_hours_confirmed=sum(evaluation.confirmed_support_hours_by_role.values()),
        support_hours_pending=pending_hours,
        cross_location_dependencies=cross,
        distinct_locations=len({c.location for c in contexts.values()}),
        min_core_overlap_hours=round(min(overlaps), 2) if overlaps else None,
    )
