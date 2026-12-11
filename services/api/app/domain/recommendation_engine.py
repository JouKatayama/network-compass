from collections.abc import Iterable
from uuid import UUID

from app.domain.enums import RecommendationType
from app.domain.metrics_definitions import (
    RECONNECT_ELIGIBLE_STATES as RECONNECT_ELIGIBLE_STATES,
)
from app.domain.metrics_definitions import (
    RECONNECT_MIN_HISTORICAL_DEPTH as RECONNECT_MIN_HISTORICAL_DEPTH,
)
from app.domain.recommendation import Recommendation, RecommendationReasonCode
from app.domain.relationships import RelationshipProfile

BECOMING_DORMANT_MAX_ACTIVATION = 0.2
BECOMING_DORMANT_MIN_DORMANCY_RATIO = 0.5

_LONG_DORMANT_RATIO = 0.8
_DEEP_RELATIONSHIP_DEPTH = 0.7


class RecommendationEngine:
    def recommend(
        self,
        current_person_id: UUID,
        profiles: Iterable[RelationshipProfile],
        *,
        limit: int = 3,
    ) -> tuple[Recommendation, ...]:
        candidates: list[tuple[float, Recommendation]] = []
        for profile in profiles:
            candidate = self._reconnect_candidate(current_person_id, profile)
            if candidate is not None:
                candidates.append(candidate)
        candidates.sort(key=lambda item: item[0], reverse=True)
        return tuple(item[1] for item in candidates[:limit])

    def _reconnect_candidate(
        self,
        current_person_id: UUID,
        profile: RelationshipProfile,
    ) -> tuple[float, Recommendation] | None:
        pair = profile.pair
        if current_person_id not in (pair.person_a_id, pair.person_b_id):
            return None
        if profile.state not in RECONNECT_ELIGIBLE_STATES:
            return None
        if profile.historical_depth < RECONNECT_MIN_HISTORICAL_DEPTH:
            return None

        other_person_id = (
            pair.person_b_id if pair.person_a_id == current_person_id else pair.person_a_id
        )
        score = (
            profile.historical_depth * (1.0 - profile.current_activation) * profile.data_confidence
        )
        reason_code = (
            RecommendationReasonCode.BECOMING_DORMANT
            if (
                profile.current_activation < BECOMING_DORMANT_MAX_ACTIVATION
                and profile.dormancy_ratio > BECOMING_DORMANT_MIN_DORMANCY_RATIO
            )
            else RecommendationReasonCode.STRONG_PAST_RELATIONSHIP
        )
        if reason_code == RecommendationReasonCode.BECOMING_DORMANT:
            reason_text = (
                "しばらく交流が途絶えています"
                if profile.dormancy_ratio > _LONG_DORMANT_RATIO
                else "最近疎遠になりつつある方です"
            )
        else:
            reason_text = (
                "以前、深くつながっていた方です"
                if profile.historical_depth > _DEEP_RELATIONSHIP_DEPTH
                else "かつて深く関わっていた方です"
            )
        recommendation = Recommendation(
            person_id=other_person_id,
            category=RecommendationType.RECONNECT,
            reason_code=reason_code,
            reason_text=reason_text,
            last_contact_at=profile.last_meaningful_interaction_at,
            relationship_state=profile.state,
            historical_depth=profile.historical_depth,
        )
        return score, recommendation
