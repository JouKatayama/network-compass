# Value Ledger: track whether CONTACTED actions led to relationship deepening.
# HC-R1: contacted person IDs are private to current_person_id; never expose to others.
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, status

from app.api.dependencies import CurrentPersonId, DatabaseSession
from app.domain.enums import RecommendationFeedbackType, RelationshipState
from app.infrastructure.persistence.repositories import (
    RecommendationFeedbackRepository,
    SqlAlchemyRelationshipProfileRepository,
)
from app.models.action_outcomes import ActionOutcomesSchema
from app.models.errors import ErrorResponseSchema

router = APIRouter(prefix="/me/action-outcomes", tags=["action-outcomes"])

ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponseSchema},
    status.HTTP_500_INTERNAL_SERVER_ERROR: {"model": ErrorResponseSchema},
}

_WINDOW_MIN_DAYS = 14
_WINDOW_MAX_DAYS = 90
_DEEPENED_STATES = frozenset(
    {
        RelationshipState.ACTIVE,
        RelationshipState.CLOSE,
        RelationshipState.RECONNECTED,
    }
)


@router.get(
    "",
    response_model=ActionOutcomesSchema,
    responses=ERROR_RESPONSES,
    summary="Get value ledger: outcomes of past CONTACTED actions",
)
def get_action_outcomes(
    current_person_id: CurrentPersonId,
    session: DatabaseSession,
) -> ActionOutcomesSchema:
    now = datetime.now(UTC)
    min_cutoff = now - timedelta(days=_WINDOW_MAX_DAYS)
    max_cutoff = now - timedelta(days=_WINDOW_MIN_DAYS)

    feedback_events = RecommendationFeedbackRepository(session).list_for_person(current_person_id)
    contacted_ids = {
        e.subject_person_id
        for e in feedback_events
        if e.feedback_type == RecommendationFeedbackType.CONTACTED
        and min_cutoff <= e.occurred_at <= max_cutoff
    }
    contacted_count = len(contacted_ids)

    if contacted_count == 0:
        return ActionOutcomesSchema(
            contacted_count=0,
            deepened_count=0,
            window_days=_WINDOW_MAX_DAYS,
            deepened_ratio=0.0,
        )

    profiles = SqlAlchemyRelationshipProfileRepository(session).list_all()
    deepened_count = sum(
        1
        for p in profiles
        if current_person_id in (p.pair.person_a_id, p.pair.person_b_id)
        and (p.pair.person_b_id if p.pair.person_a_id == current_person_id else p.pair.person_a_id)
        in contacted_ids
        and p.state in _DEEPENED_STATES
    )

    return ActionOutcomesSchema(
        contacted_count=contacted_count,
        deepened_count=deepened_count,
        window_days=_WINDOW_MAX_DAYS,
        deepened_ratio=round(deepened_count / contacted_count, 3),
    )
