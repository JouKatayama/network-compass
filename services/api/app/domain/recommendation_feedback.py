from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.domain.enums import RecommendationFeedbackType, RecommendationType
from app.domain.recommendation import RecommendationReasonCode


@dataclass(frozen=True, slots=True)
class RecommendationFeedbackEvent:
    id: UUID
    current_person_id: UUID
    subject_person_id: UUID
    category: RecommendationType
    reason_code: RecommendationReasonCode
    feedback_type: RecommendationFeedbackType
    occurred_at: datetime
    client_request_id: str
