"""What changes between two Capability Graph projections (ADR-015, CG-07). Pure.

It compares two projections of two scenarios (two options in one run, or the same purpose before
and after a replan). It reports changes only; it never decides which side is better, and it
never turns a change into a score.
"""

from collections import Counter
from enum import StrEnum

from app.tste.domain.base import TsteModel
from app.tste.domain.capability_graph import (
    AssetView,
    BackupView,
    GraphProjection,
    RoleCoverageView,
    SkillCoverageView,
    SupportView,
)
from app.tste.domain.enums import AcceptanceStatus, EvidenceLevel
from app.tste.domain.evaluation import ConstraintStatus, SkillCoverageStatus


def _either[T](before: T | None, after: T | None) -> T:
    picked = after if after is not None else before
    if picked is None:
        raise ValueError("a change needs at least one side")
    return picked


class ChangeKind(StrEnum):
    ADDED = "added"
    REMOVED = "removed"
    CHANGED = "changed"


class SkillChange(TsteModel):
    skill_id: str
    coverage_before: SkillCoverageStatus | None
    coverage_after: SkillCoverageStatus | None
    verified_level_before: EvidenceLevel | None
    verified_level_after: EvidenceLevel | None


class SupportChange(TsteModel):
    offer_id: str
    expert_label: str
    change: ChangeKind
    status_before: AcceptanceStatus | None
    status_after: AcceptanceStatus | None


class AssetChange(TsteModel):
    asset_id: str
    name: str
    change: ChangeKind
    availability_before: str | None
    availability_after: str | None


class BackupChange(TsteModel):
    person_id: str
    label: str
    change: ChangeKind


class RoleChange(TsteModel):
    role_id: str
    title: str
    assignee_before: str | None
    assignee_after: str | None
    constraint_before: ConstraintStatus | None
    constraint_after: ConstraintStatus | None
    skills: tuple[SkillChange, ...]
    support: tuple[SupportChange, ...]
    assets: tuple[AssetChange, ...]
    backups: tuple[BackupChange, ...]


class StatusCount(TsteModel):
    coverage: SkillCoverageStatus
    before: int
    after: int


class ProjectionDiff(TsteModel):
    from_run_id: str
    from_scenario_id: str
    to_run_id: str
    to_scenario_id: str
    feasibility_before: str
    feasibility_after: str
    roles: tuple[RoleChange, ...]
    unchanged_roles: int
    skill_status_counts: tuple[StatusCount, ...]
    pending_support_before: int
    pending_support_after: int
    interventions_before: int
    interventions_after: int


def _skills(before: RoleCoverageView | None, after: RoleCoverageView | None) -> list[SkillChange]:
    old: dict[str, SkillCoverageView] = {s.skill_id: s for s in before.skills} if before else {}
    new: dict[str, SkillCoverageView] = {s.skill_id: s for s in after.skills} if after else {}
    changes: list[SkillChange] = []
    for skill_id in sorted(old.keys() | new.keys()):
        a, b = old.get(skill_id), new.get(skill_id)
        if (
            a is not None
            and b is not None
            and a.coverage is b.coverage
            and a.verified_level == b.verified_level
        ):
            continue
        changes.append(
            SkillChange(
                skill_id=skill_id,
                coverage_before=a.coverage if a else None,
                coverage_after=b.coverage if b else None,
                verified_level_before=a.verified_level if a else None,
                verified_level_after=b.verified_level if b else None,
            )
        )
    return changes


def _support(
    before: RoleCoverageView | None, after: RoleCoverageView | None
) -> list[SupportChange]:
    old: dict[str, SupportView] = {s.offer_id: s for s in before.support} if before else {}
    new: dict[str, SupportView] = {s.offer_id: s for s in after.support} if after else {}
    changes: list[SupportChange] = []
    for offer_id in sorted(old.keys() | new.keys()):
        a, b = old.get(offer_id), new.get(offer_id)
        if a is not None and b is not None and a.status is b.status:
            continue
        kind = (
            ChangeKind.ADDED
            if a is None
            else ChangeKind.REMOVED
            if b is None
            else ChangeKind.CHANGED
        )
        changes.append(
            SupportChange(
                offer_id=offer_id,
                expert_label=_either(a, b).expert_label,
                change=kind,
                status_before=a.status if a else None,
                status_after=b.status if b else None,
            )
        )
    return changes


def _assets(before: RoleCoverageView | None, after: RoleCoverageView | None) -> list[AssetChange]:
    old: dict[str, AssetView] = {a.asset_id: a for a in before.assets} if before else {}
    new: dict[str, AssetView] = {a.asset_id: a for a in after.assets} if after else {}
    changes: list[AssetChange] = []
    for asset_id in sorted(old.keys() | new.keys()):
        a, b = old.get(asset_id), new.get(asset_id)
        if a is not None and b is not None and a.availability is b.availability:
            continue
        kind = (
            ChangeKind.ADDED
            if a is None
            else ChangeKind.REMOVED
            if b is None
            else ChangeKind.CHANGED
        )
        changes.append(
            AssetChange(
                asset_id=asset_id,
                name=_either(a, b).name,
                change=kind,
                availability_before=a.availability.value if a else None,
                availability_after=b.availability.value if b else None,
            )
        )
    return changes


def _backups(before: RoleCoverageView | None, after: RoleCoverageView | None) -> list[BackupChange]:
    old: dict[str, BackupView] = {b.person_id: b for b in before.backups} if before else {}
    new: dict[str, BackupView] = {b.person_id: b for b in after.backups} if after else {}
    return [
        BackupChange(
            person_id=person_id,
            label=(new.get(person_id) or old[person_id]).label,
            change=ChangeKind.ADDED if person_id not in old else ChangeKind.REMOVED,
        )
        for person_id in sorted(old.keys() ^ new.keys())
    ]


def _counts(graph: GraphProjection) -> Counter[SkillCoverageStatus]:
    return Counter(skill.coverage for role in graph.roles for skill in role.skills)


def _pending_support(graph: GraphProjection) -> int:
    return sum(
        1 for role in graph.roles for s in role.support if s.status is AcceptanceStatus.PENDING
    )


def diff_projections(before: GraphProjection, after: GraphProjection) -> ProjectionDiff:
    old = {r.role_id: r for r in before.roles}
    new = {r.role_id: r for r in after.roles}
    order = [r.role_id for r in after.roles] + [
        r.role_id for r in before.roles if r.role_id not in new
    ]
    changed: list[RoleChange] = []
    for role_id in order:
        a, b = old.get(role_id), new.get(role_id)
        skills, support = _skills(a, b), _support(a, b)
        assets, backups = _assets(a, b), _backups(a, b)
        assignee_before = a.assignee_label if a else None
        assignee_after = b.assignee_label if b else None
        constraint_before = a.constraint_status if a else None
        constraint_after = b.constraint_status if b else None
        if (
            assignee_before == assignee_after
            and constraint_before is constraint_after
            and not (skills or support or assets or backups)
        ):
            continue
        changed.append(
            RoleChange(
                role_id=role_id,
                title=_either(a, b).title,
                assignee_before=assignee_before,
                assignee_after=assignee_after,
                constraint_before=constraint_before,
                constraint_after=constraint_after,
                skills=tuple(skills),
                support=tuple(support),
                assets=tuple(assets),
                backups=tuple(backups),
            )
        )
    counts_before, counts_after = _counts(before), _counts(after)
    return ProjectionDiff(
        from_run_id=before.run_id,
        from_scenario_id=before.scenario_id,
        to_run_id=after.run_id,
        to_scenario_id=after.scenario_id,
        feasibility_before=before.feasibility,
        feasibility_after=after.feasibility,
        roles=tuple(changed),
        unchanged_roles=len(order) - len(changed),
        skill_status_counts=tuple(
            StatusCount(coverage=status, before=counts_before[status], after=counts_after[status])
            for status in SkillCoverageStatus
            if counts_before[status] or counts_after[status]
        ),
        pending_support_before=_pending_support(before),
        pending_support_after=_pending_support(after),
        interventions_before=len(before.interventions),
        interventions_after=len(after.interventions),
    )
