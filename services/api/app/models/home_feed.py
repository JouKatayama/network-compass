from datetime import datetime
from uuid import UUID

from app.domain.home_feed import NetworkUpdateType
from app.models.domain import DomainSchema


class NetworkUpdatePersonSchema(DomainSchema):
    person_id: UUID
    display_name: str
    role: str | None = None
    avatar_url: str | None = None


class NetworkUpdateItemSchema(DomainSchema):
    type: NetworkUpdateType
    person: NetworkUpdatePersonSchema
    occurred_at: datetime
    label: str


class NetworkInsightSchema(DomainSchema):
    text: str
    active_count: int
    dormant_count: int


class HomeFeedResponseSchema(DomainSchema):
    network_updates: tuple[NetworkUpdateItemSchema, ...]
    insight: NetworkInsightSchema
