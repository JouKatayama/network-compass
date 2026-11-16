from enum import StrEnum

from app.tste.domain.base import TsteModel
from app.tste.domain.enums import EvidenceLevel, Severity
from app.tste.domain.reason_codes import ReasonCode


class ConstraintStatus(StrEnum):
    PASSED = "passed"
    PENDING_CONFIRMATION = "pending_confirmation"
    REQUIRES_APPROVAL = "requires_approval"
    FAILED = "failed"


class Feasibility(StrEnum):
    INFEASIBLE = "infeasible"
    AWAITING_APPROVAL = "awaiting_approval"
    FEASIBLE_WITH_CONFIRMATIONS = "feasible_with_confirmations"
    FEASIBLE = "feasible"


class SkillCoverageStatus(StrEnum):
    MET = "met"
    SUPPORTED_STRETCH = "supported_stretch"
    UNCONFIRMED = "unconfirmed"
    BELOW_REQUIRED = "below_required"
    NOT_ASSIGNED = "not_assigned"


class ConstraintResult(TsteModel):
    constraint_id: str
    role_id: str | None
    person_id: str | None
    status: ConstraintStatus
    message: str
    reason_code: ReasonCode | None = None
    evidence_refs: tuple[str, ...] = ()
    remedies: tuple[str, ...] = ()


class SkillCoverage(TsteModel):
    skill_id: str
    required_level: EvidenceLevel
    severity: Severity
    status: SkillCoverageStatus
    # Highest currently-verified level; None means nothing verified (unknown, not "zero").
    verified_level: EvidenceLevel | None = None


class RoleCoverage(TsteModel):
    role_id: str
    assignee_id: str | None
    skills: tuple[SkillCoverage, ...]


class ConstraintCounts(TsteModel):
    passed: int
    pending_confirmation: int
    requires_approval: int
    failed: int


class Evaluation(TsteModel):
    feasibility: Feasibility
    counts: ConstraintCounts
    results: tuple[ConstraintResult, ...]
    coverage: tuple[RoleCoverage, ...]
    unfilled_critical_role_ids: tuple[str, ...]
    confirmed_support_hours_by_role: dict[str, float]

    @property
    def is_executable(self) -> bool:
        """Only a fully confirmed proposal may be shown or saved as executable."""
        return self.feasibility is Feasibility.FEASIBLE

    @property
    def failures(self) -> tuple[ConstraintResult, ...]:
        return tuple(r for r in self.results if r.status is ConstraintStatus.FAILED)
