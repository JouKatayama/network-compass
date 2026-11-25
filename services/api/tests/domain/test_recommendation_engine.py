from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.domain.enums import RecommendationType, RelationshipState
from app.domain.recommendation import RecommendationReasonCode
from app.domain.recommendation_engine import (
    RECONNECT_MIN_HISTORICAL_DEPTH,
    RecommendationEngine,
)
from app.domain.relationships import RelationshipProfile
from app.domain.value_objects import PersonPair

CALCULATED_AT = datetime(2026, 8, 10, 12, tzinfo=UTC)
LAST_AT = CALCULATED_AT - timedelta(days=90)
FIRST_AT = CALCULATED_AT - timedelta(days=365)

P1 = UUID(int=1)
P2 = UUID(int=2)
P3 = UUID(int=3)
P4 = UUID(int=4)


def _profile(
    a: UUID,
    b: UUID,
    *,
    state: RelationshipState = RelationshipState.DORMANT,
    historical_depth: float = 0.6,
    current_activation: float = 0.05,
    data_confidence: float = 0.8,
    dormancy_ratio: float = 0.7,
) -> RelationshipProfile:
    return RelationshipProfile(
        pair=PersonPair.between(a, b),
        current_activation=current_activation,
        historical_depth=historical_depth,
        digital_evidence=0.5,
        analog_evidence=0.3,
        social_context=0.2,
        reciprocity=0.5,
        channel_diversity=0.4,
        relationship_strength=0.4,
        state=state,
        first_meaningful_interaction_at=FIRST_AT,
        last_meaningful_interaction_at=LAST_AT,
        expected_cadence_days=30.0,
        dormancy_ratio=dormancy_ratio,
        data_confidence=data_confidence,
        model_version="relationship-v0.1.0",
        calculated_at=CALCULATED_AT,
    )


class TestRecommendationEngine:
    def setup_method(self) -> None:
        self.engine = RecommendationEngine()

    def test_dormant_profile_with_high_depth_is_reconnect_candidate(self) -> None:
        profile = _profile(P1, P2, state=RelationshipState.DORMANT, historical_depth=0.7)
        recs = self.engine.recommend(P1, [profile])
        assert len(recs) == 1
        assert recs[0].person_id == P2
        assert recs[0].category is RecommendationType.RECONNECT

    def test_weak_profile_with_sufficient_depth_is_reconnect_candidate(self) -> None:
        profile = _profile(P1, P2, state=RelationshipState.WEAK, historical_depth=0.4)
        recs = self.engine.recommend(P1, [profile])
        assert len(recs) == 1
        assert recs[0].person_id == P2

    def test_active_profile_is_excluded(self) -> None:
        profile = _profile(P1, P2, state=RelationshipState.ACTIVE)
        recs = self.engine.recommend(P1, [profile])
        assert recs == ()

    def test_close_profile_is_excluded(self) -> None:
        profile = _profile(P1, P2, state=RelationshipState.CLOSE)
        recs = self.engine.recommend(P1, [profile])
        assert recs == ()

    def test_new_profile_is_excluded(self) -> None:
        profile = _profile(P1, P2, state=RelationshipState.NEW)
        recs = self.engine.recommend(P1, [profile])
        assert recs == ()

    def test_low_historical_depth_below_threshold_is_excluded(self) -> None:
        profile = _profile(
            P1,
            P2,
            state=RelationshipState.DORMANT,
            historical_depth=RECONNECT_MIN_HISTORICAL_DEPTH - 0.01,
        )
        recs = self.engine.recommend(P1, [profile])
        assert recs == ()

    def test_profile_where_current_person_is_not_participant_is_excluded(self) -> None:
        profile = _profile(P2, P3)
        recs = self.engine.recommend(P1, [profile])
        assert recs == ()

    def test_candidates_ranked_by_score_descending(self) -> None:
        high_depth = _profile(P1, P2, historical_depth=0.8, current_activation=0.05)
        low_depth = _profile(P1, P3, historical_depth=0.4, current_activation=0.05)
        recs = self.engine.recommend(P1, [low_depth, high_depth])
        assert recs[0].person_id == P2
        assert recs[1].person_id == P3

    def test_limit_caps_results(self) -> None:
        profiles = [_profile(P1, UUID(int=i + 10)) for i in range(5)]
        recs = self.engine.recommend(P1, profiles, limit=3)
        assert len(recs) == 3

    def test_becoming_dormant_reason_when_high_dormancy_and_low_activation(self) -> None:
        profile = _profile(
            P1,
            P2,
            current_activation=0.1,
            dormancy_ratio=0.8,
        )
        recs = self.engine.recommend(P1, [profile])
        assert recs[0].reason_code is RecommendationReasonCode.BECOMING_DORMANT

    def test_strong_past_relationship_reason_when_dormancy_not_extreme(self) -> None:
        profile = _profile(
            P1,
            P2,
            current_activation=0.35,
            dormancy_ratio=0.3,
        )
        recs = self.engine.recommend(P1, [profile])
        assert recs[0].reason_code is RecommendationReasonCode.STRONG_PAST_RELATIONSHIP

    def test_other_person_id_is_correctly_resolved_when_current_is_person_b(self) -> None:
        profile = _profile(P2, P1)
        recs = self.engine.recommend(P1, [profile])
        assert len(recs) == 1
        assert recs[0].person_id == P2

    def test_empty_profiles_returns_empty(self) -> None:
        recs = self.engine.recommend(P1, [])
        assert recs == ()

    def test_reconnected_profile_is_excluded(self) -> None:
        profile = _profile(P1, P2, state=RelationshipState.RECONNECTED)
        recs = self.engine.recommend(P1, [profile])
        assert recs == ()

    def test_becoming_dormant_long_dormancy_text(self) -> None:
        profile = _profile(P1, P2, current_activation=0.1, dormancy_ratio=0.9)
        recs = self.engine.recommend(P1, [profile])
        assert recs[0].reason_text == "しばらく交流が途絶えています"

    def test_becoming_dormant_moderate_dormancy_text(self) -> None:
        profile = _profile(P1, P2, current_activation=0.1, dormancy_ratio=0.6)
        recs = self.engine.recommend(P1, [profile])
        assert recs[0].reason_text == "最近疎遠になりつつある方です"

    def test_strong_past_deep_relationship_text(self) -> None:
        profile = _profile(
            P1, P2, current_activation=0.35, dormancy_ratio=0.3, historical_depth=0.8
        )
        recs = self.engine.recommend(P1, [profile])
        assert recs[0].reason_text == "以前、深くつながっていた方です"

    def test_strong_past_moderate_relationship_text(self) -> None:
        profile = _profile(
            P1, P2, current_activation=0.35, dormancy_ratio=0.3, historical_depth=0.5
        )
        recs = self.engine.recommend(P1, [profile])
        assert recs[0].reason_text == "かつて深く関わっていた方です"
