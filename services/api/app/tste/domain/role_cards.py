"""Role Card edits made by PL / Staffing (FR-002). Job requirements only, never about a person.

An edit replaces a role's editable fields; the role's identity, period and hard rules stay as
they are, because approvals and contract conditions are not something this screen decides.
"""

from pydantic import Field

from app.tste.domain.base import TsteModel
from app.tste.domain.dataset import TsteDataset
from app.tste.domain.models import RoleRequirement, SkillRequirement, Text


class RoleCardInput(TsteModel):
    title: Text
    objective: Text
    capacity_hours_per_week: float = Field(gt=0, le=60)
    required_review_touchpoints_per_week: int = Field(ge=0, le=20)
    is_critical: bool
    allows_stretch: bool
    required_skills: tuple[SkillRequirement, ...] = Field(min_length=1, max_length=10)


def build_role_card(existing: RoleRequirement, data: RoleCardInput) -> RoleRequirement:
    """Validated again from scratch, so the usual role rules (unique skills, ...) still hold."""
    return RoleRequirement.model_validate({**existing.model_dump(), **data.model_dump()})


def apply_role_cards(dataset: TsteDataset, cards: tuple[RoleRequirement, ...]) -> TsteDataset:
    """An edited card replaces the role with the same id; nothing else is added or removed."""
    if not cards:
        return dataset
    edited = {c.role_id: c for c in cards}
    roles = tuple(edited.get(r.role_id, r) for r in dataset.roles)
    return dataset.model_copy(update={"roles": roles})
