from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.models.domain import DomainSchema


class SkillSchema(DomainSchema):
    skill_id: UUID
    name: str


class SkillsResponseSchema(DomainSchema):
    skills: list[SkillSchema]


class LocationsResponseSchema(DomainSchema):
    locations: list[str]


class CollaborationOutcomeRequestSchema(DomainSchema):
    event_type: str = Field(pattern=r"^(TEAM_SUGGESTION_ACCEPTED|CONTACT_INITIATED)$")
    team_member_ids: list[UUID] = Field(min_length=1, max_length=10)
    context_skill_ids: list[UUID] = Field(min_length=1, max_length=8)
    preferred_location: str | None = None
    team_id: str | None = Field(None, max_length=32)


class CollaborationOutcomeResponseSchema(DomainSchema):
    event_id: UUID
    recorded_at: datetime
