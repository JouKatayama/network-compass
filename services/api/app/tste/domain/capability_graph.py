"""Capability Graph: a read-only projection of one scenario (ADR-015). Pure.

It shows how a scenario's roles, skills, evidence, support, reusable assets, working-style
changes and stand-ins fit together. It never decides anything: every status is copied from the
scenario's own evaluation, and the constraint engine is not re-implemented here. It never
relates people to each other and never scores a person.
"""

from collections import defaultdict
from datetime import date
from enum import StrEnum

from app.tste.domain.assets import AssetAvailability, fits_for_open_skills
from app.tste.domain.base import TsteModel
from app.tste.domain.dataset import TsteDataset
from app.tste.domain.enums import (
    AcceptanceStatus,
    AssetKind,
    EvidenceLevel,
    Purpose,
    Severity,
    SupportType,
)
from app.tste.domain.evaluation import (
    ConstraintStatus,
    SkillCoverageStatus,
)
from app.tste.domain.models import CapabilityEvidence
from app.tste.domain.scenario import (
    EffectDirection,
    InterventionKind,
    InterventionOwner,
    InterventionStatus,
    OpportunityMetrics,
    ResilienceMetrics,
    Scenario,
)
from app.tste.domain.skill_map import SKILL_MAP_V1, SkillDictionary

PROJECTION_VERSION = "capgraph-2"
PURPOSE = Purpose.SCENARIO_COMPARISON

SYNTHETIC_WARNING = "これは架空データであり、実際の配置・人事判断ではありません。"
ALIAS_WARNING = "別名で結び付けた根拠は表示のためで、必須条件の判定には使っていません。"
BACKUP_WARNING = "副担当は案にすぎません。本人の合意はまだ取っていません。"
ASSET_KINDS = (InterventionKind.ASSET_REUSE, InterventionKind.APPROVED_AGENT)


class NodeType(StrEnum):
    PROJECT = "project"
    ROLE = "role"
    TASK = "task"
    SKILL = "skill"
    EVIDENCE = "evidence"
    PERSON = "person"
    SUPPORT_OFFER = "support_offer"
    ASSET = "asset"
    INTERVENTION = "intervention"


class EdgeType(StrEnum):
    PROJECT_HAS_ROLE = "PROJECT_HAS_ROLE"
    ROLE_NEEDS_SKILL = "ROLE_NEEDS_SKILL"
    TASK_REQUIRES_ROLE = "TASK_REQUIRES_ROLE"
    PERSON_ASSIGNED_TO_ROLE = "PERSON_ASSIGNED_TO_ROLE"
    PERSON_HAS_VERIFIED_EVIDENCE = "PERSON_HAS_VERIFIED_EVIDENCE"
    EVIDENCE_SUPPORTS_SKILL = "EVIDENCE_SUPPORTS_SKILL"
    OFFER_SUPPORTS_SKILL = "OFFER_SUPPORTS_SKILL"
    ROLE_NEEDS_SUPPORT = "ROLE_NEEDS_SUPPORT"
    ASSET_SUPPORTS_SKILL = "ASSET_SUPPORTS_SKILL"
    INTERVENTION_MODIFIES_TASK_OR_REVIEW = "INTERVENTION_MODIFIES_TASK_OR_REVIEW"
    BACKUP_FOR_ROLE = "BACKUP_FOR_ROLE"


class EvidenceStatus(StrEnum):
    VERIFIED = "verified"
    UNKNOWN = "unknown"
    EXPIRED = "expired"
    UNVERIFIED = "unverified"


NODE_ORDER = {t: i for i, t in enumerate(NodeType)}
_CONSTRAINT_ORDER = [
    ConstraintStatus.FAILED,
    ConstraintStatus.REQUIRES_APPROVAL,
    ConstraintStatus.PENDING_CONFIRMATION,
    ConstraintStatus.PASSED,
]


class EvidenceDetail(TsteModel):
    level: EvidenceLevel
    status: EvidenceStatus
    verified_at: date | None = None
    valid_until: date | None = None
    provenance: str | None = None
    allowed_purposes: tuple[Purpose, ...] = ()


class GraphNode(TsteModel):
    id: str
    type: NodeType
    label: str
    status: str | None = None
    evidence: EvidenceDetail | None = None


class GraphEdge(TsteModel):
    source: str
    target: str
    type: EdgeType
    coverage: SkillCoverageStatus | None = None
    required_level: EvidenceLevel | None = None
    severity: Severity | None = None
    verified_level: EvidenceLevel | None = None
    support_status: AcceptanceStatus | None = None
    hours_per_week: float | None = None


class SkillCoverageView(TsteModel):
    skill_id: str
    required_level: EvidenceLevel
    severity: Severity
    coverage: SkillCoverageStatus
    verified_level: EvidenceLevel | None
    evidence_ids: tuple[str, ...]


class SupportView(TsteModel):
    request_id: str
    offer_id: str
    expert_label: str
    support_type: SupportType
    hours_per_week: float
    status: AcceptanceStatus


class AssetView(TsteModel):
    """A reusable asset that may be named. One that may not be reused never gets a view."""

    asset_id: str
    name: str
    kind: AssetKind
    availability: AssetAvailability
    skill_id: str


class BackupView(TsteModel):
    """A possible stand-in. Nobody has agreed yet, and the evaluation does not count them."""

    person_id: str
    label: str
    agreement: str
    evidence_ids: tuple[str, ...]


class RoleCoverageView(TsteModel):
    role_id: str
    title: str
    is_critical: bool
    assignee_id: str | None
    assignee_label: str | None
    constraint_status: ConstraintStatus | None
    skills: tuple[SkillCoverageView, ...]
    support: tuple[SupportView, ...]
    assets: tuple[AssetView, ...] = ()
    backups: tuple[BackupView, ...] = ()


class InterventionView(TsteModel):
    """A change to how the team works. It never changes who is on the team."""

    intervention_id: str
    kind: InterventionKind
    summary: str
    rationale: str
    owner: InterventionOwner
    status: InterventionStatus
    role_id: str | None
    effort_hours_per_week: float | None


class EffectView(TsteModel):
    """A direction only, never a number: nothing here has been validated."""

    metric: str
    direction: EffectDirection
    confidence: str


class GraphProjection(TsteModel):
    projection_version: str = PROJECTION_VERSION
    taxonomy_version: str
    rules_version: str
    snapshot_hash: str
    data_class: str = "synthetic"
    run_id: str
    scenario_id: str
    feasibility: str
    nodes: tuple[GraphNode, ...]
    edges: tuple[GraphEdge, ...]
    roles: tuple[RoleCoverageView, ...]
    warnings: tuple[str, ...]
    interventions: tuple[InterventionView, ...] = ()
    expected_effects: tuple[EffectView, ...] = ()
    blocked_asset_refs: tuple[str, ...] = ()
    opportunity: OpportunityMetrics | None = None
    resilience: ResilienceMetrics | None = None


def evidence_status(item: CapabilityEvidence, as_of: date) -> EvidenceStatus:
    if item.level is EvidenceLevel.UNKNOWN:
        return EvidenceStatus.UNKNOWN
    if item.is_expired(as_of):
        return EvidenceStatus.EXPIRED
    return EvidenceStatus.VERIFIED if item.is_verified(as_of) else EvidenceStatus.UNVERIFIED


def _worst(statuses: list[ConstraintStatus]) -> ConstraintStatus | None:
    for candidate in _CONSTRAINT_ORDER:
        if candidate in statuses:
            return candidate
    return None


def build_projection(
    *,
    dataset: TsteDataset,
    scenario: Scenario,
    as_of: date,
    run_id: str,
    snapshot_hash: str,
    rules_version: str,
    dictionary: SkillDictionary = SKILL_MAP_V1,
) -> GraphProjection:
    """Derive the projection from the scenario's own evaluation. Same inputs, same output."""
    evaluation = scenario.evaluation
    coverage_of = {c.role_id: c for c in evaluation.coverage}
    assigned = {a.role_id: a.person_id for a in scenario.proposal.assignments}
    persons = {p.person_id: p for p in dataset.persons}
    offers = {o.offer_id: o for o in dataset.support_offers}
    role_results: dict[str, list[ConstraintStatus]] = defaultdict(list)
    for result in evaluation.results:
        if result.role_id is not None:
            role_results[result.role_id].append(result.status)

    evidence_for: dict[tuple[str, str], list[CapabilityEvidence]] = defaultdict(list)
    for item in dataset.evidence:
        if PURPOSE in item.allowed_purposes:
            evidence_for[(item.person_id, dictionary.canonical(item.skill_id))].append(item)

    backups_of: dict[str, list[str]] = defaultdict(list)
    for backup in scenario.proposal.backups:
        backups_of[backup.role_id].append(backup.person_id)

    assets_of: dict[str, list[AssetView]] = defaultdict(list)
    if scenario.opportunity is not None or any(
        i.kind in ASSET_KINDS for i in scenario.interventions
    ):
        by_id = {a.asset_id: a for a in dataset.assets}
        for fit in fits_for_open_skills(dataset, evaluation, as_of):
            if fit.availability is AssetAvailability.BLOCKED:
                continue
            asset = by_id[fit.asset.asset_id]
            assets_of[fit.role_id].append(
                AssetView(
                    asset_id=asset.asset_id,
                    name=asset.name,
                    kind=asset.kind,
                    availability=fit.availability,
                    skill_id=dictionary.canonical(fit.skill_id),
                )
            )

    nodes: dict[str, GraphNode] = {}
    edges: dict[tuple[str, str, str], GraphEdge] = {}
    used_alias = False

    def node(
        node_id: str,
        node_type: NodeType,
        label: str,
        *,
        status: str | None = None,
        evidence: EvidenceDetail | None = None,
    ) -> None:
        nodes.setdefault(
            node_id,
            GraphNode(id=node_id, type=node_type, label=label, status=status, evidence=evidence),
        )

    def edge(
        source: str,
        target: str,
        edge_type: EdgeType,
        *,
        coverage: SkillCoverageStatus | None = None,
        required_level: EvidenceLevel | None = None,
        severity: Severity | None = None,
        verified_level: EvidenceLevel | None = None,
        support_status: AcceptanceStatus | None = None,
        hours_per_week: float | None = None,
    ) -> None:
        edges[(edge_type.value, source, target)] = GraphEdge(
            source=source,
            target=target,
            type=edge_type,
            coverage=coverage,
            required_level=required_level,
            severity=severity,
            verified_level=verified_level,
            support_status=support_status,
            hours_per_week=hours_per_week,
        )

    def add_evidence(person_id: str, skill_id: str, skill_node: str) -> list[str]:
        """The person's evidence for one required skill, shown only where it may be seen."""
        nonlocal used_alias
        shown: list[str] = []
        for item in evidence_for[(person_id, dictionary.canonical(skill_id))]:
            used_alias = used_alias or item.skill_id != skill_id
            status = evidence_status(item, as_of)
            evidence_node = f"evidence:{item.evidence_id}"
            node(
                evidence_node,
                NodeType.EVIDENCE,
                f"{item.level.value} の根拠" if item.level.ordinal else "未確認の根拠",
                status=status.value,
                evidence=EvidenceDetail(
                    level=item.level,
                    status=status,
                    verified_at=item.verified_at,
                    valid_until=item.valid_until,
                    provenance=item.provenance,
                    allowed_purposes=item.allowed_purposes,
                ),
            )
            edge(evidence_node, skill_node, EdgeType.EVIDENCE_SUPPORTS_SKILL)
            if status is EvidenceStatus.VERIFIED:
                edge(f"person:{person_id}", evidence_node, EdgeType.PERSON_HAS_VERIFIED_EVIDENCE)
            shown.append(item.evidence_id)
        return shown

    for project in dataset.projects:
        node(f"project:{project.project_id}", NodeType.PROJECT, project.name)

    role_views: list[RoleCoverageView] = []
    for role in dataset.roles:
        role_node = f"role:{role.role_id}"
        person_id = assigned.get(role.role_id)
        constraint = _worst(role_results.get(role.role_id, []))
        node(
            role_node,
            NodeType.ROLE,
            role.title,
            status=constraint.value if constraint else None,
        )
        edge(f"project:{role.project_id}", role_node, EdgeType.PROJECT_HAS_ROLE)
        if person_id is not None:
            person = persons[person_id]
            node(f"person:{person_id}", NodeType.PERSON, person.pseudonym)
            edge(f"person:{person_id}", role_node, EdgeType.PERSON_ASSIGNED_TO_ROLE)

        role_coverage = coverage_of.get(role.role_id)
        by_skill = {s.skill_id: s for s in role_coverage.skills} if role_coverage else {}
        skill_views: list[SkillCoverageView] = []
        for requirement in role.required_skills:
            canonical = dictionary.canonical(requirement.skill_id)
            skill_node = f"skill:{canonical}"
            node(skill_node, NodeType.SKILL, canonical)
            judged = by_skill.get(requirement.skill_id)
            coverage = judged.status if judged else SkillCoverageStatus.NOT_ASSIGNED
            verified = judged.verified_level if judged else None
            edge(
                role_node,
                skill_node,
                EdgeType.ROLE_NEEDS_SKILL,
                coverage=coverage,
                required_level=requirement.min_evidence_level,
                severity=requirement.severity,
                verified_level=verified,
            )
            evidence_ids = (
                add_evidence(person_id, requirement.skill_id, skill_node) if person_id else []
            )
            skill_views.append(
                SkillCoverageView(
                    skill_id=canonical,
                    required_level=requirement.min_evidence_level,
                    severity=requirement.severity,
                    coverage=coverage,
                    verified_level=verified,
                    evidence_ids=tuple(sorted(set(evidence_ids))),
                )
            )

        support_views: list[SupportView] = []
        for request in scenario.support_plan:
            offer = offers.get(request.offer_id)
            if request.role_id != role.role_id or offer is None or not offer.is_usable(as_of):
                continue
            expert = persons[offer.expert_person_id]
            offer_node = f"offer:{offer.offer_id}"
            node(
                offer_node,
                NodeType.SUPPORT_OFFER,
                f"{expert.pseudonym}の支援",
                status=request.acceptance_status.value,
            )
            edge(
                role_node,
                offer_node,
                EdgeType.ROLE_NEEDS_SUPPORT,
                support_status=request.acceptance_status,
                hours_per_week=request.hours_per_week,
            )
            for skill_id in offer.skill_ids:
                target = dictionary.canonical(skill_id)
                if f"skill:{target}" in nodes and any(
                    dictionary.canonical(r.skill_id) == target for r in role.required_skills
                ):
                    edge(offer_node, f"skill:{target}", EdgeType.OFFER_SUPPORTS_SKILL)
            support_views.append(
                SupportView(
                    request_id=request.request_id,
                    offer_id=offer.offer_id,
                    expert_label=expert.pseudonym,
                    support_type=offer.support_type,
                    hours_per_week=request.hours_per_week,
                    status=request.acceptance_status,
                )
            )

        asset_views = sorted(
            assets_of.get(role.role_id, []), key=lambda a: (a.asset_id, a.skill_id)
        )
        for view in asset_views:
            asset_node = f"asset:{view.asset_id}"
            node(asset_node, NodeType.ASSET, view.name, status=view.availability.value)
            edge(asset_node, f"skill:{view.skill_id}", EdgeType.ASSET_SUPPORTS_SKILL)

        backup_views: list[BackupView] = []
        for backup_id in sorted(set(backups_of.get(role.role_id, []))):
            stand_in = persons[backup_id]
            node(f"person:{backup_id}", NodeType.PERSON, stand_in.pseudonym)
            edge(f"person:{backup_id}", role_node, EdgeType.BACKUP_FOR_ROLE)
            shown: list[str] = []
            for requirement in role.required_skills:
                skill_node = f"skill:{dictionary.canonical(requirement.skill_id)}"
                shown += add_evidence(backup_id, requirement.skill_id, skill_node)
            backup_views.append(
                BackupView(
                    person_id=backup_id,
                    label=stand_in.pseudonym,
                    agreement="pending",
                    evidence_ids=tuple(sorted(set(shown))),
                )
            )

        role_views.append(
            RoleCoverageView(
                role_id=role.role_id,
                title=role.title,
                is_critical=role.is_critical,
                assignee_id=person_id,
                assignee_label=persons[person_id].pseudonym if person_id else None,
                constraint_status=constraint,
                skills=tuple(skill_views),
                support=tuple(sorted(support_views, key=lambda s: s.request_id)),
                assets=tuple(asset_views),
                backups=tuple(backup_views),
            )
        )

    for task in dataset.tasks:
        task_node = f"task:{task.task_id}"
        node(task_node, NodeType.TASK, task.title)
        edge(task_node, f"role:{task.role_id}", EdgeType.TASK_REQUIRES_ROLE)

    team_wide = f"project:{dataset.projects[0].project_id}" if dataset.projects else None
    for change in scenario.interventions:
        item_node = f"intervention:{change.intervention_id}"
        node(item_node, NodeType.INTERVENTION, change.summary, status=change.status.value)
        target_node = f"role:{change.role_id}" if change.role_id else team_wide
        if target_node is not None:
            edge(item_node, target_node, EdgeType.INTERVENTION_MODIFIES_TASK_OR_REVIEW)

    warnings = [SYNTHETIC_WARNING]
    if used_alias:
        warnings.append(ALIAS_WARNING)
    if scenario.proposal.backups:
        warnings.append(BACKUP_WARNING)
    return GraphProjection(
        taxonomy_version=dictionary.version,
        rules_version=rules_version,
        snapshot_hash=snapshot_hash,
        run_id=run_id,
        scenario_id=scenario.scenario_id,
        feasibility=evaluation.feasibility.value,
        nodes=tuple(sorted(nodes.values(), key=lambda n: (NODE_ORDER[n.type], n.id))),
        edges=tuple(sorted(edges.values(), key=lambda e: (e.type.value, e.source, e.target))),
        roles=tuple(role_views),
        warnings=tuple(warnings),
        interventions=tuple(
            InterventionView(
                intervention_id=i.intervention_id,
                kind=i.kind,
                summary=i.summary,
                rationale=i.rationale,
                owner=i.owner,
                status=i.status,
                role_id=i.role_id,
                effort_hours_per_week=i.effort_hours_per_week,
            )
            for i in scenario.interventions
        ),
        expected_effects=tuple(
            EffectView(metric=e.metric, direction=e.direction, confidence=e.confidence)
            for e in scenario.expected_effects
        ),
        blocked_asset_refs=tuple(sorted(b.ref for b in scenario.blocked_assets)),
        opportunity=scenario.opportunity,
        resilience=scenario.resilience,
    )
