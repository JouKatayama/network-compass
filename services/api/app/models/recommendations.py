from uuid import UUID

from pydantic import AwareDatetime, Field

from app.domain.enums import RecommendationFeedbackType, RecommendationType, RelationshipState
from app.domain.recommendation import RecommendationReasonCode
from app.models.domain import DomainSchema


class RecommendationPersonSchema(DomainSchema):
    person_id: UUID
    display_name: str
    role: str | None = None
    organization_id: UUID | None = None
    organization_name: str | None = None
    location: str | None = None
    avatar_url: str | None = None
    skill_names: list[str] = []


class RecommendationSchema(DomainSchema):
    person: RecommendationPersonSchema
    category: RecommendationType
    reason_code: RecommendationReasonCode
    reason_text: str
    last_contact_at: AwareDatetime | None = None
    relationship_state: RelationshipState | None = None
    historical_depth: float | None = None


class RecommendationsResponseSchema(DomainSchema):
    items: tuple[RecommendationSchema, ...]


class RecommendationFeedbackRequestSchema(DomainSchema):
    subject_person_id: UUID
    category: RecommendationType
    reason_code: RecommendationReasonCode
    feedback_type: RecommendationFeedbackType
    client_request_id: str = Field(min_length=1, max_length=128)


class RecommendationFeedbackResponseSchema(DomainSchema):
    feedback_id: UUID
    subject_person_id: UUID
    feedback_type: RecommendationFeedbackType
    occurred_at: AwareDatetime
    replayed: bool = False
