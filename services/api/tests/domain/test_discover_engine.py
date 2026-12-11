from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.domain.discover_engine import (
    DiscoverEngine,
    PersonContextSet,
)
from app.domain.enums import RecommendationType, RelationshipState
from app.domain.recommendation import RecommendationReasonCode
from app.domain.relationships import RelationshipProfile
from app.domain.value_objects import PersonPair

CALCULATED_AT = datetime(2026, 8, 10, 12, tzinfo=UTC)
LAST_AT = CALCULATED_AT - timedelta(days=90)
FIRST_AT = CALCULATED_AT - timedelta(days=365)

P1 = UUID(int=1)
P2 = UUID(int=2)
P3 = UUID(int=3)
P4 = UUID(int=4)
P5 = UUID(int=5)

ORG_A = UUID(int=100)
ORG_B = UUID(int=101)
PROJ_X = UUID(int=200)
PROJ_Y = UUID(int=201)
COM_A = UUID(int=300)
ACT_A = UUID(int=400)


def _profile(
    a: UUID,
    b: UUID,
    *,
    state: RelationshipState = RelationshipState.ACTIVE,
    historical_depth: float = 0.5,
    current_activation: float = 0.5,
    data_confidence: float = 0.8,
    dormancy_ratio: float = 0.2,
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


def _ctx(
    *,
    project_ids: frozenset[UUID] = frozenset(),
    community_ids: frozenset[UUID] = frozenset(),
    activity_ids: frozenset[UUID] = frozenset(),
    org_unit_id: UUID | None = None,
) -> PersonContextSet:
    return PersonContextSet(
        project_ids=project_ids,
        community_ids=community_ids,
        activity_ids=activity_ids,
        org_unit_id=org_unit_id,
    )


ENGINE = DiscoverEngine()


class TestDiscoverEngine:
    def test_shared_project_is_discover_candidate(self) -> None:
        ctx = {
            P1: _ctx(project_ids=frozenset([PROJ_X])),
            P2: _ctx(project_ids=frozenset([PROJ_X])),
        }
        results = ENGINE.discover(P1, [P1, P2], [], ctx)
        assert len(results) == 1
        assert results[0].person_id == P2
        assert results[0].category == RecommendationType.DISCOVER
        assert results[0].reason_code == RecommendationReasonCode.COMMON_ACTIVITY

    def test_shared_community_is_discover_candidate(self) -> None:
        ctx = {
            P1: _ctx(community_ids=frozenset([COM_A])),
            P2: _ctx(community_ids=frozenset([COM_A])),
        }
        results = ENGINE.discover(P1, [P1, P2], [], ctx)
        assert len(results) == 1
        assert results[0].reason_code == RecommendationReasonCode.COMMON_COMMUNITY

    def test_shared_activity_is_discover_candidate(self) -> None:
        ctx = {
            P1: _ctx(activity_ids=frozenset([ACT_A])),
            P2: _ctx(activity_ids=frozenset([ACT_A])),
        }
        results = ENGINE.discover(P1, [P1, P2], [], ctx)
        assert len(results) == 1
        assert results[0].reason_code == RecommendationReasonCode.COMMON_ACTIVITY

    def test_active_state_is_excluded(self) -> None:
        ctx = {P1: _ctx(project_ids=frozenset([PROJ_X])), P2: _ctx(project_ids=frozenset([PROJ_X]))}
        profiles = [_profile(P1, P2, state=RelationshipState.ACTIVE)]
        results = ENGINE.discover(P1, [P1, P2], profiles, ctx)
        assert results == ()

    def test_close_state_is_excluded(self) -> None:
        ctx = {P1: _ctx(project_ids=frozenset([PROJ_X])), P2: _ctx(project_ids=frozenset([PROJ_X]))}
        profiles = [_profile(P1, P2, state=RelationshipState.CLOSE)]
        results = ENGINE.discover(P1, [P1, P2], profiles, ctx)
        assert results == ()

    def test_reconnected_state_is_excluded(self) -> None:
        ctx = {P1: _ctx(project_ids=frozenset([PROJ_X])), P2: _ctx(project_ids=frozenset([PROJ_X]))}
        profiles = [_profile(P1, P2, state=RelationshipState.RECONNECTED)]
        results = ENGINE.discover(P1, [P1, P2], profiles, ctx)
        assert results == ()

    def test_dormant_state_is_excluded(self) -> None:
        ctx = {P1: _ctx(project_ids=frozenset([PROJ_X])), P2: _ctx(project_ids=frozenset([PROJ_X]))}
        profiles = [_profile(P1, P2, state=RelationshipState.DORMANT)]
        results = ENGINE.discover(P1, [P1, P2], profiles, ctx)
        assert results == ()

    def test_weak_high_depth_is_excluded(self) -> None:
        ctx = {P1: _ctx(project_ids=frozenset([PROJ_X])), P2: _ctx(project_ids=frozenset([PROJ_X]))}
        profiles = [_profile(P1, P2, state=RelationshipState.WEAK, historical_depth=0.4)]
        results = ENGINE.discover(P1, [P1, P2], profiles, ctx)
        assert results == ()

    def test_weak_low_depth_with_context_is_candidate(self) -> None:
        ctx = {P1: _ctx(project_ids=frozenset([PROJ_X])), P2: _ctx(project_ids=frozenset([PROJ_X]))}
        profiles = [_profile(P1, P2, state=RelationshipState.WEAK, historical_depth=0.1)]
        results = ENGINE.discover(P1, [P1, P2], profiles, ctx)
        assert len(results) == 1
        assert results[0].person_id == P2

    def test_org_proximity_without_context_is_candidate(self) -> None:
        ctx = {
            P1: _ctx(org_unit_id=ORG_A),
            P2: _ctx(org_unit_id=ORG_A),
        }
        results = ENGINE.discover(P1, [P1, P2], [], ctx)
        assert len(results) == 1
        assert results[0].reason_code == RecommendationReasonCode.ORG_PROXIMITY

    def test_different_org_without_context_is_excluded(self) -> None:
        ctx = {
            P1: _ctx(org_unit_id=ORG_A),
            P2: _ctx(org_unit_id=ORG_B),
        }
        results = ENGINE.discover(P1, [P1, P2], [], ctx)
        assert results == ()

    def test_who_a_candidate_is_connected_with_is_not_used(self) -> None:
        # P3 has a strong tie with both P1 and P2. That is other people's relationship data: it
        # must neither bring P2 into the list nor give a reason (ADR-020 R-5).
        ctx = {P1: _ctx(org_unit_id=ORG_A), P2: _ctx(org_unit_id=ORG_B), P3: _ctx()}
        profiles = [
            _profile(P1, P3, state=RelationshipState.ACTIVE),
            _profile(P2, P3, state=RelationshipState.ACTIVE),
        ]
        results = ENGINE.discover(P1, [P1, P2, P3], profiles, ctx)
        assert P2 not in {r.person_id for r in results}

    def test_the_candidates_own_ties_change_neither_score_nor_reason(self) -> None:
        ctx = {
            P1: _ctx(community_ids=frozenset([COM_A])),
            P2: _ctx(community_ids=frozenset([COM_A])),
            P3: _ctx(),
        }
        bare = ENGINE.discover(P1, [P1, P2, P3], [], ctx)
        tied = ENGINE.discover(
            P1,
            [P1, P2, P3],
            [
                _profile(P1, P3, state=RelationshipState.ACTIVE),
                _profile(P2, P3, state=RelationshipState.ACTIVE),
            ],
            ctx,
        )
        assert [(r.person_id, r.reason_code, r.reason_text) for r in tied] == [
            (r.person_id, r.reason_code, r.reason_text) for r in bare
        ]
        assert all(r.reason_code is not RecommendationReasonCode.MUTUAL_CONNECTION for r in tied)

    def test_candidates_ranked_by_score_descending(self) -> None:
        # P2: 1 shared project (score 3), P3: 1 shared community (score 2)
        ctx = {
            P1: _ctx(project_ids=frozenset([PROJ_X]), community_ids=frozenset([COM_A])),
            P2: _ctx(project_ids=frozenset([PROJ_X])),
            P3: _ctx(community_ids=frozenset([COM_A])),
        }
        results = ENGINE.discover(P1, [P1, P2, P3], [], ctx)
        assert len(results) == 2
        assert results[0].person_id == P2
        assert results[1].person_id == P3

    def test_limit_caps_results(self) -> None:
        ctx = {pid: _ctx(project_ids=frozenset([PROJ_X])) for pid in [P1, P2, P3, P4]}
        results = ENGINE.discover(P1, [P1, P2, P3, P4], [], ctx, limit=2)
        assert len(results) == 2

    def test_current_person_id_excluded_from_candidates(self) -> None:
        ctx = {P1: _ctx(project_ids=frozenset([PROJ_X]))}
        results = ENGINE.discover(P1, [P1], [], ctx)
        assert results == ()

    def test_empty_person_ids_returns_empty(self) -> None:
        results = ENGINE.discover(P1, [], [], {})
        assert results == ()

    def test_reason_text_includes_count_for_common_activity(self) -> None:
        ctx = {
            P1: _ctx(project_ids=frozenset([PROJ_X, PROJ_Y])),
            P2: _ctx(project_ids=frozenset([PROJ_X, PROJ_Y])),
        }
        results = ENGINE.discover(P1, [P1, P2], [], ctx)
        assert results[0].reason_text == "共通のプロジェクト・活動が2件あります"

    def test_reason_text_includes_count_for_common_community(self) -> None:
        ctx = {
            P1: _ctx(community_ids=frozenset([COM_A])),
            P2: _ctx(community_ids=frozenset([COM_A])),
        }
        results = ENGINE.discover(P1, [P1, P2], [], ctx)
        assert results[0].reason_text == "共通のコミュニティが1件あります"

    def test_reason_text_org_proximity(self) -> None:
        ctx = {P1: _ctx(org_unit_id=ORG_A), P2: _ctx(org_unit_id=ORG_A)}
        results = ENGINE.discover(P1, [P1, P2], [], ctx)
        assert results[0].reason_text == "同じ組織にいます"

    def test_two_common_activity_cards_have_different_texts_if_different_counts(self) -> None:
        ctx = {
            P1: _ctx(project_ids=frozenset([PROJ_X, PROJ_Y]), activity_ids=frozenset([ACT_A])),
            P2: _ctx(project_ids=frozenset([PROJ_X, PROJ_Y])),
            P3: _ctx(activity_ids=frozenset([ACT_A])),
        }
        results = ENGINE.discover(P1, [P1, P2, P3], [], ctx)
        texts = [r.reason_text for r in results]
        assert texts[0] != texts[1]  # 2件 vs 1件で異なる
