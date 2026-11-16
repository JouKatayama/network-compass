"""S4 Opportunity and S5 Resilience: what each looks for, and how it is measured (ADR-013).

Neither ranks people. S4 counts support from outside the team and reusable assets; S5 counts
which roles have a stand-in who could take over if the main person is away.
"""

from collections import Counter
from dataclasses import dataclass, field
from datetime import date

from app.tste.domain.assemble import Assembled
from app.tste.domain.assets import AssetAvailability, fits_for_open_skills
from app.tste.domain.dataset import TsteDataset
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


def choose_backups(team: TeamProposal, options: dict[str, list[Option]]) -> tuple[Backup, ...]:
    """A stand-in per role, taken from people who already meet that role's necessary conditions.

    A person is never the stand-in for a role they already hold. People with fewer open
    (unconfirmed) skills come first, then people who carry the fewest duties so far, so that one
    absence does not remove several cover-ups at once.
    """
    duties = Counter(a.person_id for a in team.assignments)
    backups: list[Backup] = []
    for assignment in sorted(team.assignments, key=lambda a: a.role_id):
        candidates = [
            o for o in options.get(assignment.role_id, []) if o.person_id != assignment.person_id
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
    front: list[Candidate],
    dataset: TsteDataset,
    as_of: date,
    backup_options: dict[str, list[Option]],
) -> ExtendedPicks:
    """Choose the S4 and S5 teams from the non-dominated candidates. Deterministic: ties by key."""
    picks = ExtendedPicks()
    critical = frozenset(r.role_id for r in dataset.roles if r.is_critical)

    opportunity = {key: opportunity_metrics(item[0], as_of) for key, item in front}
    open_ones = [
        (key, item)
        for key, item in front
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

    backups = {key: choose_backups(item[0].proposal, backup_options) for key, item in front}
    resilience = {
        key: resilience_metrics(item[0].proposal, backups[key], critical) for key, item in front
    }
    covered = [(key, item) for key, item in front if resilience[key].backup_coverage > 0]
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
