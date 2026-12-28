from datetime import date
from typing import Annotated, Self

from pydantic import Field, StringConstraints, model_validator

from app.tste.domain.base import TsteModel
from app.tste.domain.enums import (
    AcceptanceStatus,
    AssetKind,
    CollaborationNeed,
    CommunicationChannel,
    EvidenceLevel,
    HardRuleType,
    HumanAiMode,
    Purpose,
    ReuseRights,
    Severity,
    SupportType,
    WorkMode,
)

Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
SkillId = Annotated[
    str, StringConstraints(pattern=r"^(IND|FNC|TEC|ROL|BEH)-[A-Z0-9]+(-[A-Z0-9]+)*$")
]


def _check_period(start: date, end: date, *, name: str) -> None:
    if end < start:
        raise ValueError(f"{name}: end must not be before start")


class Period(TsteModel):
    start: date
    end: date

    @model_validator(mode="after")
    def _valid(self) -> Self:
        _check_period(self.start, self.end, name="period")
        return self

    def overlaps(self, other: "Period") -> bool:
        return self.start <= other.end and other.start <= self.end


class Project(TsteModel):
    project_id: Identifier
    name: Text
    outcome: Text
    period: Period
    work_locations: tuple[Text, ...] = ()


class HardRule(TsteModel):
    rule_type: HardRuleType
    description: Text
    severity: Severity = Severity.HARD
    requires_approval: bool = False


class SkillRequirement(TsteModel):
    skill_id: SkillId
    min_evidence_level: EvidenceLevel
    must_verify: bool = True
    severity: Severity = Severity.HARD

    @model_validator(mode="after")
    def _level_is_verified(self) -> Self:
        if self.min_evidence_level is EvidenceLevel.UNKNOWN:
            raise ValueError("min_evidence_level must be L1-L5; 'unknown' is not a requirement")
        return self


class RoleRequirement(TsteModel):
    role_id: Identifier
    project_id: Identifier
    title: Text
    objective: Text
    period: Period
    required_skills: tuple[SkillRequirement, ...] = Field(min_length=1)
    capacity_hours_per_week: float = Field(gt=0, le=60)
    hard_rules: tuple[HardRule, ...] = ()
    required_review_touchpoints_per_week: int = Field(default=0, ge=0, le=20)
    is_critical: bool = True
    allows_stretch: bool = False

    @model_validator(mode="after")
    def _unique_skills(self) -> Self:
        ids = [s.skill_id for s in self.required_skills]
        if len(ids) != len(set(ids)):
            raise ValueError(f"role {self.role_id}: duplicate skill_id in required_skills")
        return self


class Task(TsteModel):
    task_id: Identifier
    role_id: Identifier
    title: Text
    dependency_ids: tuple[Identifier, ...] = ()
    human_ai_mode: HumanAiMode = HumanAiMode.HUMAN_ONLY
    reviewer_role_id: Identifier | None = None


class TstePerson(TsteModel):
    """Job-related reference only. No protected attributes or personality fields (HC-T3)."""

    person_id: Identifier
    pseudonym: Text
    current_role: Text
    grade_ref: Identifier | None = None
    approved_scope: tuple[Purpose, ...] = (Purpose.SCENARIO_COMPARISON,)
    can_serve_as_approver: bool = False


class CapabilityEvidence(TsteModel):
    evidence_id: Identifier
    person_id: Identifier
    skill_id: SkillId
    level: EvidenceLevel
    provenance: Text | None = None
    verified_by: Identifier | None = None
    verified_at: date | None = None
    valid_until: date | None = None
    allowed_purposes: tuple[Purpose, ...] = (Purpose.SCENARIO_COMPARISON,)

    @model_validator(mode="after")
    def _verified_levels_need_provenance(self) -> Self:
        if self.level is not EvidenceLevel.UNKNOWN and self.provenance is None:
            raise ValueError(f"{self.evidence_id}: verified level {self.level} requires provenance")
        if self.verified_at and self.valid_until:
            _check_period(self.verified_at, self.valid_until, name="evidence validity")
        return self

    def is_expired(self, as_of: date) -> bool:
        return self.valid_until is not None and self.valid_until < as_of

    def is_verified(self, as_of: date) -> bool:
        return (
            self.level is not EvidenceLevel.UNKNOWN
            and self.verified_by is not None
            and not self.is_expired(as_of)
        )


class WorkContext(TsteModel):
    """Work Context areas 1-4 (proximity, mode, overlap, channel); requirements §4.5."""

    location: Text
    work_mode: WorkMode
    utc_offset_hours: float = Field(default=9, ge=-12, le=14)
    core_hours_start: int = Field(default=10, ge=0, le=23)
    core_hours_end: int = Field(default=17, ge=1, le=24)
    channels: tuple[CommunicationChannel, ...] = ()

    @model_validator(mode="after")
    def _core_hours(self) -> Self:
        if self.core_hours_end <= self.core_hours_start:
            raise ValueError("core_hours_end must be after core_hours_start")
        return self


class CapacityWindow(TsteModel):
    capacity_id: Identifier
    person_id: Identifier
    period: Period
    available_hours_per_week: float = Field(ge=0, le=60)
    work_context: WorkContext


class SharedPreference(TsteModel):
    """Person-disclosed Will/Career/Stretch/work-style (data class B). Usable only if disclosed."""

    preference_id: Identifier
    person_id: Identifier
    disclosure_scope: tuple[Purpose, ...] = ()
    career_goals: tuple[Text, ...] = ()
    stretch_skill_ids: tuple[SkillId, ...] = ()
    collaboration_needs: tuple[CollaborationNeed, ...] = ()
    review_touchpoints_per_week: int | None = Field(default=None, ge=0, le=20)
    expires_at: date | None = None
    revoked: bool = False

    def is_usable_for(self, purpose: Purpose, as_of: date) -> bool:
        return (
            not self.revoked
            and purpose in self.disclosure_scope
            and (self.expires_at is None or self.expires_at >= as_of)
        )


class SupportOffer(TsteModel):
    """Expert/Mentor availability declared by the person. Never derived from relationships."""

    offer_id: Identifier
    expert_person_id: Identifier
    skill_ids: tuple[SkillId, ...] = Field(min_length=1)
    support_type: SupportType
    max_hours_per_week: float = Field(gt=0, le=20)
    disclosure_scope: tuple[Purpose, ...] = (Purpose.EXPERT_SUPPORT,)
    expires_at: date | None = None
    revoked: bool = False

    def is_usable(self, as_of: date) -> bool:
        return (
            not self.revoked
            and Purpose.EXPERT_SUPPORT in self.disclosure_scope
            and (self.expires_at is None or self.expires_at >= as_of)
        )


class SupportRequest(TsteModel):
    """A concrete request to an expert. Counts toward confirmed hours only once ACCEPTED."""

    request_id: Identifier
    offer_id: Identifier
    role_id: Identifier
    hours_per_week: float = Field(gt=0, le=20)
    acceptance_status: AcceptanceStatus = AcceptanceStatus.PENDING
    # A request the engine drafted for a plan and nobody has sent (ADR-024 Q-4). Screens read
    # this, never the id's shape.
    is_draft: bool = False


class AssetRef(TsteModel):
    """An existing agent, knowledge item, IP or template that could be reused (ADR-013).

    An asset supports a role; it never stands in for a person's qualification.
    """

    asset_id: Identifier
    name: Text
    kind: AssetKind
    capability_ids: tuple[SkillId, ...] = Field(min_length=1, max_length=10)
    owner_ref: Text
    maturity: Text = "validated"
    reuse_rights: ReuseRights
    classification: Text = "internal"
    allowed_purposes: tuple[Purpose, ...] = (Purpose.SCENARIO_COMPARISON,)
    approved_at: date | None = None
    expires_at: date | None = None

    @model_validator(mode="after")
    def _dates(self) -> Self:
        if self.approved_at and self.expires_at:
            _check_period(self.approved_at, self.expires_at, name=f"asset {self.asset_id}")
        return self
