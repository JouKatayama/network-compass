from typing import Literal
from uuid import UUID

from app.models.domain import DomainSchema


class InsightActionSchema(DomainSchema):
    kind: Literal["PEOPLE_SEARCH", "SETTINGS_SKILLS"]
    label: str
    organization_id: UUID | None = None


class InsightSchema(DomainSchema):
    insight_id: str
    kind: Literal["ORG_BRIDGE", "SKILL_VISIBILITY"]
    headline: str
    basis: str
    action: InsightActionSchema


class InsightsResponseSchema(DomainSchema):
    items: list[InsightSchema]
    notice: str
