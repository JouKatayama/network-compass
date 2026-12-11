from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from app.domain.enums import RecommendationType, RelationshipState


class RecommendationReasonCode(StrEnum):
    STRONG_PAST_RELATIONSHIP = "STRONG_PAST_RELATIONSHIP"
    BECOMING_DORMANT = "BECOMING_DORMANT"
    COMMON_ACTIVITY = "COMMON_ACTIVITY"
    COMMON_COMMUNITY = "COMMON_COMMUNITY"
    # No longer produced (ADR-020 R-5). Kept so stored feedback with this code still reads.
    MUTUAL_CONNECTION = "MUTUAL_CONNECTION"
    ORG_PROXIMITY = "ORG_PROXIMITY"
    INVESTMENT_POTENTIAL = "INVESTMENT_POTENTIAL"


@dataclass(frozen=True, slots=True)
class Recommendation:
    person_id: UUID
    category: RecommendationType
    reason_code: RecommendationReasonCode
    reason_text: str
    last_contact_at: datetime | None
    relationship_state: RelationshipState | None
    historical_depth: float = 0.0
