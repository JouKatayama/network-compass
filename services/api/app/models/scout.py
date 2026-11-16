from uuid import UUID

from app.models.domain import DomainSchema
from app.models.people import PersonIdentitySchema


class ScoutSkillSchema(DomainSchema):
    skill_id: UUID
    name: str


class ScoutPersonSchema(DomainSchema):
    person: PersonIdentitySchema
    public_skills: list[ScoutSkillSchema]


class ScoutSearchResponseSchema(DomainSchema):
    items: list[ScoutPersonSchema]
    skill_name: str | None = None
