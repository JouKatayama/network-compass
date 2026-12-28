"""S4 Opportunity and S5 Resilience: what each looks for, and how it is measured (ADR-013, 025).

Neither ranks people. S4 counts support from outside the team and reusable assets; S5 counts
which roles have a stand-in who could take over if the main person is away.
"""

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date

from app.tste.domain.assemble import Assembled
from app.tste.domain.assets import AssetAvailability, fits_for_open_skills
from app.tste.domain.dataset import TsteDataset
from app.tste.domain.models import RoleRequirement
from app.tste.domain.proposal import Backup, TeamProposal
from app.tste.domain.reason_codes import REASON_CATALOG, ReasonCode
from app.tste.domain.scenario import (
    ObjectiveMetrics,
    OpportunityMetrics,
    ResilienceMetrics,
    ScenarioPurpose,
    UnavailablePurpose,
)
from app.tste.domain.search import Option

Key = tuple[tuple[str, str], ...]
Candidate = tuple[Key, tuple[Assembled, ObjectiveMetrics]]


def opportunity_metrics(assembled: Assembled, as_of: date) -> OpportunityMetrics:
    team = {a.person_id for a in assembled.proposal.assignments}
    offers = {o.offer_id: o for o in assembled.dataset.support_offers}
    outside = {
        r.offer_id
        for r in assembled.support_plan
        if r.offer_id in offers and offers[r.offer_id].expert_person_id not in team
    }
    fits = fits_for_open_skills(assembled.dataset, assembled.evaluation, as_of)
    assets = {f.asset.asset_id for f in fits if f.availability is not AssetAvailability.BLOCKED}
    return OpportunityMetrics(external_support_count=len(outside), asset_reuse_count=len(assets))


def choose_backups(
    team: TeamProposal,
    options: dict[str, list[Option]],
    roles: Mapping[str, RoleRequirement] | None = None,
) -> tuple[Backup, ...]:
    """A stand-in per role, taken from people who already meet that role's necessary conditions.

    A person is never the stand-in for a role they already hold. With ``roles`` given, a person
    is a stand-in only if they could take the role on top of what they already do in this team
    in the same period: a name on paper without the hours is no stand-in (ADR-025, v10 AT-R09).
    People with fewer open (unconfirmed) skills come first, then people who carry the fewest
    duties so far, so that one absence does not remove several cover-ups at once.
    """
    duties = Counter(a.person_id for a in team.assignments)
    held: dict[str, list[str]] = {}
    for a in team.assignments:
        held.setdefault(a.person_id, []).append(a.role_id)

    def has_room(option: Option) -> bool:
        if roles is None or option.role_id not in roles:
            return True
        role = roles[option.role_id]
        already = sum(
            roles[other].capacity_hours_per_week
            for other in held.get(option.person_id, [])
            if other in roles and roles[other].period.overlaps(role.period)
        )
        return already + role.capacity_hours_per_week <= option.available_hours

    backups: list[Backup] = []
    for assignment in sorted(team.assignments, key=lambda a: a.role_id):
        candidates = [
            o
            for o in options.get(assignment.role_id, [])
            if o.person_id != assignment.person_id and has_room(o)
        ]
        if not candidates:
            continue
        best = min(
            candidates,
            key=lambda o: (o.is_stretch, o.pending_skills, duties[o.person_id], o.person_id),
        )
        duties[best.person_id] += 1
        backups.append(Backup(role_id=assignment.role_id, person_id=best.person_id))
    return tuple(backups)


def resilience_metrics(
    team: TeamProposal, backups: tuple[Backup, ...], critical: frozenset[str]
) -> ResilienceMetrics:
    covered = {b.role_id for b in backups}
    roles = {a.role_id for a in team.assignments}
    spof = sum(1 for r in roles if r in critical and r not in covered)
    most = max(Counter(a.person_id for a in team.assignments).values(), default=0)
    return ResilienceMetrics(
        single_points_of_failure=spof,
        backup_coverage=(len(covered & roles) / len(roles)) if roles else 0.0,
        max_roles_per_person=most,
    )


@dataclass
class ExtendedPicks:
    purposes: dict[Key, list[ScenarioPurpose]] = field(default_factory=dict)
    unavailable: list[UnavailablePurpose] = field(default_factory=list)
    backups: dict[Key, tuple[Backup, ...]] = field(default_factory=dict)
    opportunity: dict[Key, OpportunityMetrics] = field(default_factory=dict)
    resilience: dict[Key, ResilienceMetrics] = field(default_factory=dict)


def _missing(purpose: ScenarioPurpose, code: ReasonCode, detail: str) -> UnavailablePurpose:
    return UnavailablePurpose(
        purpose=purpose,
        reason_code=code,
        detail=detail,
        safe_alternatives=REASON_CATALOG[code].safe_alternatives,
    )


def pick_extended(
    pool: list[Candidate],
    dataset: TsteDataset,
    as_of: date,
    backup_options: dict[str, list[Option]],
) -> ExtendedPicks:
    """Choose the S4 and S5 teams. Deterministic: ties by key.

    ``pool`` is every candidate that passed the necessary conditions, not only the S1-S3 Pareto
    front (ADR-025): the front is drawn on eight indicators that leave out outside support and
    stand-ins, so the best S4 or S5 team could otherwise be dropped before it is looked at.
    """
    picks = ExtendedPicks()
    critical = frozenset(r.role_id for r in dataset.roles if r.is_critical)
    roles = {r.role_id: r for r in dataset.roles}

    opportunity = {key: opportunity_metrics(item[0], as_of) for key, item in pool}
    open_ones = [
        (key, item)
        for key, item in pool
        if opportunity[key].external_support_count + opportunity[key].asset_reuse_count > 0
    ]
    if open_ones:
        key, _ = min(
            open_ones,
            key=lambda c: (
                -(opportunity[c[0]].external_support_count + opportunity[c[0]].asset_reuse_count),
                -c[1][1].verified_skill_coverage,
                float(c[1][1].unconfirmed_items),
                c[0],
            ),
        )
        picks.purposes.setdefault(key, []).append(ScenarioPurpose.OPPORTUNITY)
        picks.opportunity[key] = opportunity[key]
    else:
        picks.unavailable.append(
            _missing(
                ScenarioPurpose.OPPORTUNITY,
                ReasonCode.NETWORK_ACCESS_DENIED,
                "チーム外の支援（Expert・再利用できる資産）を取り込める組合せがありません",
            )
        )

    backups = {key: choose_backups(item[0].proposal, backup_options, roles) for key, item in pool}
    resilience = {
        key: resilience_metrics(item[0].proposal, backups[key], critical) for key, item in pool
    }
    covered = [(key, item) for key, item in pool if resilience[key].backup_coverage > 0]
    if covered:
        key, _ = min(
            covered,
            key=lambda c: (
                resilience[c[0]].single_points_of_failure,
                -resilience[c[0]].backup_coverage,
                resilience[c[0]].max_roles_per_person,
                float(c[1][1].unconfirmed_items),
                -c[1][1].verified_skill_coverage,
                c[0],
            ),
        )
        picks.purposes.setdefault(key, []).append(ScenarioPurpose.RESILIENCE)
        picks.backups[key] = backups[key]
        picks.resilience[key] = resilience[key]
    else:
        picks.unavailable.append(
            _missing(
                ScenarioPurpose.RESILIENCE,
                ReasonCode.INFEASIBLE_HARD_CONSTRAINT,
                "必須条件を満たす副担当を置ける Role がありません",
            )
        )
    return picks
