from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from uuid import UUID

from app.domain.enums import RecommendationType, RelationshipState
from app.domain.recommendation import Recommendation, RecommendationReasonCode
from app.domain.relationships import RelationshipProfile
from app.domain.value_objects import PersonPair

DISCOVER_MIN_SCORE = 1.0
DISCOVER_ORG_PROXIMITY_SCORE = 0.5
DISCOVER_STRONG_STATES = frozenset({RelationshipState.ACTIVE, RelationshipState.CLOSE})
DISCOVER_INELIGIBLE_STATES = frozenset(
    {
        RelationshipState.ACTIVE,
        RelationshipState.CLOSE,
        RelationshipState.RECONNECTED,
        RelationshipState.DORMANT,
    }
)
# Must match recommendation_engine.RECONNECT_MIN_HISTORICAL_DEPTH
_RECONNECT_MIN_HISTORICAL_DEPTH = 0.3

_ORG_PROXIMITY_TEXT = "同じ組織にいます"


@dataclass(frozen=True, slots=True)
class PersonContextSet:
    project_ids: frozenset[UUID]
    community_ids: frozenset[UUID]  # left_at is None のみ（現役メンバー）
    activity_ids: frozenset[UUID]  # visibility != PRIVATE のみ
    org_unit_id: UUID | None


class DiscoverEngine:
    def discover(
        self,
        current_person_id: UUID,
        all_person_ids: Iterable[UUID],
        profiles: Iterable[RelationshipProfile],
        context_by_person: Mapping[UUID, PersonContextSet],
        *,
        limit: int = 3,
    ) -> tuple[Recommendation, ...]:
        profile_by_pair: dict[PersonPair, RelationshipProfile] = {}
        for p in profiles:
            profile_by_pair[p.pair] = p

        # 各人物が ACTIVE/CLOSE なつながりを持つ相手の集合
        strong_by_person: dict[UUID, set[UUID]] = {}
        for pair, p in profile_by_pair.items():
            if p.state in DISCOVER_STRONG_STATES:
                strong_by_person.setdefault(pair.person_a_id, set()).add(pair.person_b_id)
                strong_by_person.setdefault(pair.person_b_id, set()).add(pair.person_a_id)

        ctx_current = context_by_person.get(current_person_id)
        candidates: list[tuple[float, Recommendation]] = []

        for other_id in all_person_ids:
            if other_id == current_person_id:
                continue

            profile: RelationshipProfile | None = profile_by_pair.get(
                PersonPair.between(current_person_id, other_id)
            )
            if profile is not None:
                if profile.state in DISCOVER_INELIGIBLE_STATES:
                    continue
                if (
                    profile.state == RelationshipState.WEAK
                    and profile.historical_depth >= _RECONNECT_MIN_HISTORICAL_DEPTH
                ):
                    continue

            score, reason_code, reason_text = _compute_score(
                current_person_id,
                other_id,
                ctx_current,
                context_by_person.get(other_id),
                strong_by_person,
            )
            if score == 0.0:
                continue

            candidates.append(
                (
                    score,
                    Recommendation(
                        person_id=other_id,
                        category=RecommendationType.DISCOVER,
                        reason_code=reason_code,
                        reason_text=reason_text,
                        last_contact_at=None,
                        relationship_state=profile.state if profile is not None else None,
                    ),
                )
            )

        candidates.sort(key=lambda item: item[0], reverse=True)
        return tuple(item[1] for item in candidates[:limit])


def _compute_score(
    current_person_id: UUID,
    other_id: UUID,
    ctx_current: PersonContextSet | None,
    ctx_other: PersonContextSet | None,
    strong_by_person: dict[UUID, set[UUID]],
) -> tuple[float, RecommendationReasonCode, str]:
    mutual_connections = len(
        strong_by_person.get(current_person_id, frozenset())
        & strong_by_person.get(other_id, frozenset())
    )

    shared_projects = 0
    shared_communities = 0
    shared_activities = 0
    if ctx_current is not None and ctx_other is not None:
        shared_projects = len(ctx_current.project_ids & ctx_other.project_ids)
        shared_communities = len(ctx_current.community_ids & ctx_other.community_ids)
        shared_activities = len(ctx_current.activity_ids & ctx_other.activity_ids)

    base = shared_projects * 3 + shared_communities * 2 + shared_activities * 1
    bonus = min(mutual_connections, 3) * 2
    score = float(base + bonus)

    if score == 0.0:
        # ORG_PROXIMITY フォールバック
        if (
            ctx_current is not None
            and ctx_other is not None
            and ctx_current.org_unit_id is not None
            and ctx_current.org_unit_id == ctx_other.org_unit_id
        ):
            return (
                DISCOVER_ORG_PROXIMITY_SCORE,
                RecommendationReasonCode.ORG_PROXIMITY,
                _ORG_PROXIMITY_TEXT,
            )
        return 0.0, RecommendationReasonCode.ORG_PROXIMITY, ""

    if mutual_connections > 0:
        reason_code = RecommendationReasonCode.MUTUAL_CONNECTION
        reason_text = f"共通のつながりが{mutual_connections}人います"
    elif shared_projects > 0 or shared_activities > 0:
        reason_code = RecommendationReasonCode.COMMON_ACTIVITY
        count = shared_projects + shared_activities
        reason_text = f"共通のプロジェクト・活動が{count}件あります"
    elif shared_communities > 0:
        reason_code = RecommendationReasonCode.COMMON_COMMUNITY
        reason_text = f"共通のコミュニティが{shared_communities}件あります"
    else:
        reason_code = RecommendationReasonCode.ORG_PROXIMITY
        reason_text = _ORG_PROXIMITY_TEXT

    return score, reason_code, reason_text
