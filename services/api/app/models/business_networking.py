from typing import Literal
from uuid import UUID

from app.models.domain import DomainSchema


BusinessNetworkingTier = Literal["direct", "intro", "nurture"]


class BusinessNetworkingPersonSchema(DomainSchema):
    person_id: UUID
    display_name: str
    role: str | None = None
    organization_name: str | None = None
    avatar_url: str | None = None
    skill_names: list[str] = []
    tier: BusinessNetworkingTier
    reason_text: str


class BusinessNetworkingCandidatesSchema(DomainSchema):
    skill_name: str
    direct: list[BusinessNetworkingPersonSchema] = []
    intro: list[BusinessNetworkingPersonSchema] = []
    nurture: list[BusinessNetworkingPersonSchema] = []
