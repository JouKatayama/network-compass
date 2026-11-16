"""API read models. They expose only what a screen needs (data minimisation, NFR-11)."""

from datetime import date, datetime

from pydantic import Field

from app.tste.domain.base import TsteModel
from app.tste.domain.diff import RunDiff
from app.tste.domain.enums import AssetKind, SupportType
from app.tste.domain.models import Project, RoleRequirement, Task
from app.tste.domain.personal import PersonInputs
from app.tste.domain.proposal import Assignment
from app.tste.domain.replan import ReplanEvent, ReplanImpact
from app.tste.domain.scenario import (
    Exclusion,
    ObjectivePolicy,
    Pin,
    ScenarioRun,
    SearchConfig,
)


class DatasetSummary(TsteModel):
    dataset_id: str
    name: str
    description: str
    as_of: date
    project_count: int
    role_count: int
    person_count: int
    is_fictitious: bool = True


class ProjectOverview(TsteModel):
    dataset: DatasetSummary
    projects: tuple[Project, ...]
    roles: tuple[RoleRequirement, ...]
    tasks: tuple[Task, ...]


class PersonLabel(TsteModel):
    """Pseudonym and current role only. No grade, evidence detail, or personal attributes."""

    person_id: str
    pseudonym: str
    current_role: str


class RoleLabel(TsteModel):
    role_id: str
    project_id: str
    title: str
    capacity_hours_per_week: float
    is_critical: bool


class OfferLabel(TsteModel):
    offer_id: str
    expert_person_id: str
    skill_ids: tuple[str, ...]
    support_type: SupportType


class AssetLabel(TsteModel):
    """A reusable asset that may be named. Assets that may not be reused never appear here."""

    asset_id: str
    name: str
    kind: AssetKind


class StoredRun(TsteModel):
    run_id: str
    dataset_id: str
    created_at: datetime
    project: Project
    people: tuple[PersonLabel, ...]
    roles: tuple[RoleLabel, ...]
    offers: tuple[OfferLabel, ...]
    assets: tuple[AssetLabel, ...] = ()
    run: ScenarioRun
    parent_run_id: str | None = None
    applied_events: tuple[ReplanEvent, ...] = ()
    config: SearchConfig = Field(default_factory=SearchConfig)
    person_inputs: PersonInputs = Field(default_factory=PersonInputs)


class RunRequest(TsteModel):
    seed: int = Field(default=0, ge=0, le=2**31 - 1)
    policy: ObjectivePolicy | None = None
    pins: tuple[Pin, ...] = ()
    exclusions: tuple[Exclusion, ...] = ()
    keep_team_fixed: bool = False


class RecomputeRequest(TsteModel):
    """Changes applied on top of an existing run. None/empty keeps the previous value."""

    seed: int | None = Field(default=None, ge=0, le=2**31 - 1)
    policy: ObjectivePolicy | None = None
    pins: tuple[Pin, ...] | None = None
    exclusions: tuple[Exclusion, ...] | None = None
    keep_team_fixed: bool | None = None
    events: tuple[ReplanEvent, ...] = ()


class RecomputeResult(TsteModel):
    base_run_id: str
    after: StoredRun
    diff: RunDiff
    impact: ReplanImpact | None


class TeamEditRequest(TsteModel):
    assignments: tuple[Assignment, ...]
