from datetime import date
from enum import StrEnum

from pydantic import Field

from app.tste.domain.base import TsteModel
from app.tste.domain.evaluation import Evaluation
from app.tste.domain.models import SupportRequest
from app.tste.domain.proposal import Assignment, TeamProposal
from app.tste.domain.reason_codes import ReasonCode

RULES_VERSION = "tste-rules-3"
SEARCH_VERSION = "tste-search-1"


class ScenarioPurpose(StrEnum):
    DELIVERY = "delivery"
    BALANCED = "balanced"
    GROWTH = "growth"
    OPPORTUNITY = "opportunity"
    RESILIENCE = "resilience"
    # ADR-013: same members as today, different way of working.
    REALIGN = "realign"


class ObjectivePolicy(TsteModel):
    """Human-set emphasis and hard criteria for a run (FR-033).

    Weights scale how strongly the search prefers each trait (1.0 = default). The two criteria
    are *required* conditions: candidates that break them are never considered.
    """

    pending_weight: float = Field(default=1.0, ge=0, le=5)
    stretch_weight: float = Field(default=1.0, ge=0, le=5)
    load_weight: float = Field(default=1.0, ge=0, le=5)
    location_weight: float = Field(default=1.0, ge=0, le=5)
    multirole_weight: float = Field(default=1.0, ge=0, le=5)
    verified_only: bool = False
    max_peak_utilization: float | None = Field(default=None, gt=0, le=1.5)


class Pin(TsteModel):
    """Keep this person in this role in every generated scenario."""

    role_id: str
    person_id: str


class Exclusion(TsteModel):
    """Never consider this person (for one role, or for all roles when role_id is None)."""

    person_id: str
    role_id: str | None = None


class SearchConfig(TsteModel):
    seed: int = 0
    # ADR-013: keep every role with today's person; only the way of working is searched.
    keep_team_fixed: bool = False
    policy: ObjectivePolicy = Field(default_factory=ObjectivePolicy)
    pins: tuple[Pin, ...] = ()
    exclusions: tuple[Exclusion, ...] = ()
    node_budget: int = Field(default=40_000, ge=100)
    solutions_per_vector: int = Field(default=8, ge=1, le=64)
    time_limit_seconds: float = Field(default=10.0, gt=0)


class ObjectiveMetrics(TsteModel):
    """Objective-by-objective indicators for a team. Deliberately never combined into one score."""

    critical_role_coverage: float
    verified_skill_coverage: float
    unconfirmed_items: int
    peak_utilization: float
    multi_role_people: int
    stretch_roles: int
    disclosed_stretch_wishes: int
    support_hours_confirmed: float
    support_hours_pending: float
    cross_location_dependencies: int
    distinct_locations: int
    min_core_overlap_hours: float | None


class Explanation(TsteModel):
    why_selected: tuple[str, ...]
    benefits: tuple[str, ...]
    tradeoffs: tuple[str, ...]
    uncertainties: tuple[str, ...]
    differences_from_other_scenarios: tuple[str, ...]
    evidence_refs: tuple[str, ...]
    data_as_of: date


class InterventionKind(StrEnum):
    ASSIGN_REVIEWER = "assign_reviewer"
    DEFINITION_OF_DONE = "definition_of_done"
    DECISION_LOG = "decision_log"
    REVIEW_CADENCE = "review_cadence"
    SYNC_WINDOW = "sync_window"
    MENTOR_REVIEW = "mentor_review"
    APPROVED_AGENT = "approved_agent"
    ASSET_REUSE = "asset_reuse"


class InterventionStatus(StrEnum):
    PROPOSED = "proposed"
    PENDING_ACCEPTANCE = "pending_acceptance"
    PENDING_APPROVAL = "pending_approval"
    CONFIRMED = "confirmed"


class InterventionOwner(StrEnum):
    PL = "pl"
    TEAM = "team"
    REVIEWER = "reviewer"
    EXPERT = "expert"


class Intervention(TsteModel):
    """A change to how the team works. It never changes who is on the team (ADR-013)."""

    intervention_id: str
    kind: InterventionKind
    summary: str
    rationale: str
    owner: InterventionOwner
    status: InterventionStatus
    role_id: str | None = None
    effort_hours_per_week: float | None = None


class EffectDirection(StrEnum):
    IMPROVE = "improve"
    NEUTRAL = "neutral"
    WORSEN = "worsen"
    UNKNOWN = "unknown"


class ExpectedEffect(TsteModel):
    """A direction only, never a number: nothing here has been validated (HC-T1, FR-044)."""

    metric: str
    direction: EffectDirection
    confidence: str = "hypothesis"


class BlockedAsset(TsteModel):
    """An asset that may not be reused: an anonymous reference and a code, nothing else."""

    ref: str
    reason_code: ReasonCode = ReasonCode.ASSET_NOT_PERMITTED


class OpportunityMetrics(TsteModel):
    """S4: help from outside the team. Counts, never a ranking of the people involved."""

    external_support_count: int
    asset_reuse_count: int


class ResilienceMetrics(TsteModel):
    """S5: how much of the team can be covered if one person is away."""

    single_points_of_failure: int
    backup_coverage: float
    max_roles_per_person: int


class Scenario(TsteModel):
    scenario_id: str
    purposes: tuple[ScenarioPurpose, ...]
    proposal: TeamProposal
    support_plan: tuple[SupportRequest, ...]
    evaluation: Evaluation
    metrics: ObjectiveMetrics
    explanation: Explanation
    provisional: bool = False
    human_decision_required: bool = True
    interventions: tuple[Intervention, ...] = ()
    expected_effects: tuple[ExpectedEffect, ...] = ()
    blocked_assets: tuple[BlockedAsset, ...] = ()
    opportunity: OpportunityMetrics | None = None
    resilience: ResilienceMetrics | None = None


class UnavailablePurpose(TsteModel):
    purpose: ScenarioPurpose
    reason_code: ReasonCode
    detail: str
    safe_alternatives: tuple[str, ...]


class GenerationFailure(TsteModel):
    reason_code: ReasonCode
    detail: str
    blocking_role_ids: tuple[str, ...] = ()
    safe_alternatives: tuple[str, ...] = ()


class RunMetadata(TsteModel):
    snapshot_hash: str
    rules_version: str
    search_version: str
    seed: int
    as_of: date
    node_budget: int
    nodes_examined: int
    candidate_teams_examined: int
    exhausted: bool
    timed_out: bool
    elapsed_ms: int


class WorkContextAction(TsteModel):
    topic: str
    action: str
    rationale: str


class OperatingImprovement(TsteModel):
    """Collaboration changes that keep the members exactly as they are (FR-037)."""

    base_assignments: tuple[Assignment, ...]
    friction: ObjectiveMetrics
    actions: tuple[WorkContextAction, ...]
    note: str = "人員は変更しません。運営ルールの見直し案です。"


class ScenarioRun(TsteModel):
    metadata: RunMetadata
    scenarios: tuple[Scenario, ...]
    unavailable_purposes: tuple[UnavailablePurpose, ...] = ()
    failure: GenerationFailure | None = None
    operating_improvement: OperatingImprovement | None = None

    def without_timing(self) -> "ScenarioRun":
        """Content that must be reproducible for the same snapshot and seed (NFR-08)."""
        return self.model_copy(
            update={"metadata": self.metadata.model_copy(update={"elapsed_ms": 0})}
        )
