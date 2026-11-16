from datetime import datetime
from uuid import UUID

from app.models.domain import DomainSchema


class MySkillSchema(DomainSchema):
    skill_id: UUID
    name: str
    declared_at: datetime
    is_public: bool = False


class MySkillsResponseSchema(DomainSchema):
    skills: list[MySkillSchema]


class AddSkillRequestSchema(DomainSchema):
    skill_id: UUID


class ToggleSkillVisibilitySchema(DomainSchema):
    is_public: bool
