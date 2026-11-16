from uuid import UUID

from app.domain.ramp_engine import NetworkRampPhase
from app.models.domain import DomainSchema


class RampPersonSchema(DomainSchema):
    person_id: UUID
    display_name: str
    role: str | None = None
    avatar_url: str | None = None


class RampRecommendationSchema(DomainSchema):
    person: RampPersonSchema
    type: str = "RAMP"
    reason_codes: tuple[str, ...]
    score: int


class NetworkRampResponseSchema(DomainSchema):
    eligible: bool
    phase: NetworkRampPhase | None = None
    phase_label: str | None = None
    recommendations: tuple[RampRecommendationSchema, ...]
    insight: str | None = None
