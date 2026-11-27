"""Complement plan: what could cover a gap, taken only from what the run holds (CG-05). Pure.

For every skill a scenario does not fully meet, it lists the complements that already sit in this
scenario and, separately, the ones that sit in the run's other scenarios. It invents nothing: it
generates no new support request, no new stand-in, no new asset use. It never changes a status,
never says which complement is best, and never turns anything into a score. Only an accepted support
request is counted by the evaluation; every other complement is shown with its own state.
"""

from collections.abc import Sequence
from enum import StrEnum

from app.tste.domain.assets import AssetAvailability
from app.tste.domain.base import TsteModel
from app.tste.domain.capability_graph import (
    EdgeType,
    EvidenceStatus,
    GraphProjection,
    NodeType,
    RoleCoverageView,
    SkillCoverageView,
)
from app.tste.domain.enums import EvidenceLevel, Severity
from app.tste.domain.evaluation import SkillCoverageStatus
from app.tste.domain.scenario import InterventionKind

PLAN_VERSION = "complements-1"

SYNTHETIC_WARNING = "これは架空データであり、実際の配置・人事判断ではありません。"
NOT_JUDGED_WARNING = (
    "補完の候補は、判定を変えません。判定に数えているのは、承諾済みの支援だけです。"
    "副担当は本人の合意がなく、資産は再利用の承認が済むまで、見直しは実施されるまで、"
    "確定した補完ではありません。"
)
REVIEW_KINDS = (
    InterventionKind.ASSIGN_REVIEWER,
    InterventionKind.MENTOR_REVIEW,
    InterventionKind.REVIEW_CADENCE,
)


class ComplementKind(StrEnum):
    SUPPORT = "support"
    ASSET = "asset"
    BACKUP = "backup"
    REVIEW = "review"


KIND_ORDER = {kind: i for i, kind in enumerate(ComplementKind)}


class Complement(TsteModel):
    """One thing that could cover a gap, in the state the scenario holds it."""

    kind: ComplementKind
    ref: str
    label: str
    status: str
    hours_per_week: float | None = None


class ComplementElsewhere(TsteModel):
    """A complement that another scenario of the same run holds. Choosing it means choosing that
    scenario or replanning; this plan does not move it into the scenario being read."""

    scenario_id: str
    complement: Complement


class GapPlan(TsteModel):
    role_id: str
    role_title: str
    skill_id: str
    coverage: SkillCoverageStatus
    required_level: EvidenceLevel
    severity: Severity
    verified_level: EvidenceLevel | None
    here: tuple[Complement, ...]
    elsewhere: tuple[ComplementElsewhere, ...]


class ComplementPlan(TsteModel):
    plan_version: str = PLAN_VERSION
    projection_version: str
    taxonomy_version: str
    rules_version: str
    snapshot_hash: str
    data_class: str = "synthetic"
    run_id: str
    scenario_id: str
    feasibility: str
    gaps: tuple[GapPlan, ...]
    gaps_without_any_complement: int
    warnings: tuple[str, ...]


def _supports(graph: GraphProjection, offer_id: str, skill_id: str) -> bool:
    wanted = (EdgeType.OFFER_SUPPORTS_SKILL, f"offer:{offer_id}", f"skill:{skill_id}")
    return any((e.type, e.source, e.target) == wanted for e in graph.edges)


def _verified_for_skill(graph: GraphProjection, evidence_ids: Sequence[str], skill_id: str) -> bool:
    """A stand-in is offered for a skill only on evidence that is currently verified."""
    offered = {f"evidence:{evidence_id}" for evidence_id in evidence_ids}
    for_skill = {
        e.source
        for e in graph.edges
        if e.type is EdgeType.EVIDENCE_SUPPORTS_SKILL and e.target == f"skill:{skill_id}"
    }
    return any(
        n.id in offered
        and n.id in for_skill
        and n.evidence is not None
        and n.evidence.status is EvidenceStatus.VERIFIED
        for n in graph.nodes
        if n.type is NodeType.EVIDENCE
    )


def complements_for(
    graph: GraphProjection, view: RoleCoverageView, skill: SkillCoverageView
) -> tuple[Complement, ...]:
    """The complements one projection already holds for one skill of one role."""
    found: list[Complement] = []
    for support in view.support:
        if _supports(graph, support.offer_id, skill.skill_id):
            found.append(
                Complement(
                    kind=ComplementKind.SUPPORT,
                    ref=support.offer_id,
                    label=support.expert_label,
                    status=support.status.value,
                    hours_per_week=support.hours_per_week,
                )
            )
    for asset in view.assets:
        if asset.skill_id == skill.skill_id and asset.availability is not AssetAvailability.BLOCKED:
            found.append(
                Complement(
                    kind=ComplementKind.ASSET,
                    ref=asset.asset_id,
                    label=asset.name,
                    status=asset.availability.value,
                )
            )
    for backup in view.backups:
        if _verified_for_skill(graph, backup.evidence_ids, skill.skill_id):
            found.append(
                Complement(
                    kind=ComplementKind.BACKUP,
                    ref=backup.person_id,
                    label=backup.label,
                    status=backup.agreement,
                )
            )
    for change in graph.interventions:
        if change.kind in REVIEW_KINDS and change.role_id in (None, view.role_id):
            found.append(
                Complement(
                    kind=ComplementKind.REVIEW,
                    ref=change.intervention_id,
                    label=change.summary,
                    status=change.status.value,
                    hours_per_week=change.effort_hours_per_week,
                )
            )
    return tuple(sorted(found, key=lambda c: (KIND_ORDER[c.kind], c.ref)))


def plan_complements(focal: GraphProjection, others: Sequence[GraphProjection]) -> ComplementPlan:
    """Gaps of `focal`, with the complements `focal` holds and those `others` hold.

    `others` are the other scenarios of the same run (the same dataset, so the same roles).
    """
    unique = {g.scenario_id: g for g in others if g.scenario_id != focal.scenario_id}
    siblings = [unique[scenario_id] for scenario_id in sorted(unique)]
    other_roles = {g.scenario_id: {r.role_id: r for r in g.roles} for g in siblings}
    gaps: list[GapPlan] = []
    for view in focal.roles:
        for skill in view.skills:
            if skill.coverage is SkillCoverageStatus.MET:
                continue
            here = complements_for(focal, view, skill)
            held = {(c.kind, c.ref) for c in here}
            elsewhere: list[ComplementElsewhere] = []
            for sibling in siblings:
                role = other_roles[sibling.scenario_id].get(view.role_id)
                match = (
                    next((s for s in role.skills if s.skill_id == skill.skill_id), None)
                    if role
                    else None
                )
                if role is None or match is None:
                    continue
                for complement in complements_for(sibling, role, match):
                    if (complement.kind, complement.ref) not in held:
                        elsewhere.append(
                            ComplementElsewhere(
                                scenario_id=sibling.scenario_id, complement=complement
                            )
                        )
            gaps.append(
                GapPlan(
                    role_id=view.role_id,
                    role_title=view.title,
                    skill_id=skill.skill_id,
                    coverage=skill.coverage,
                    required_level=skill.required_level,
                    severity=skill.severity,
                    verified_level=skill.verified_level,
                    here=here,
                    elsewhere=tuple(
                        sorted(
                            elsewhere,
                            key=lambda e: (
                                e.scenario_id,
                                KIND_ORDER[e.complement.kind],
                                e.complement.ref,
                            ),
                        )
                    ),
                )
            )
    return ComplementPlan(
        projection_version=focal.projection_version,
        taxonomy_version=focal.taxonomy_version,
        rules_version=focal.rules_version,
        snapshot_hash=focal.snapshot_hash,
        run_id=focal.run_id,
        scenario_id=focal.scenario_id,
        feasibility=focal.feasibility,
        gaps=tuple(gaps),
        gaps_without_any_complement=sum(1 for g in gaps if not g.here and not g.elsewhere),
        warnings=(SYNTHETIC_WARNING, NOT_JUDGED_WARNING),
    )
