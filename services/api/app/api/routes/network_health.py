from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, status

from app.api.dependencies import CurrentPersonId, DatabaseSession
from app.domain.enums import RelationshipState
from app.infrastructure.persistence.repositories import (
    SqlAlchemyFactRepository,
    SqlAlchemyRelationshipProfileRepository,
)
from app.models.errors import ErrorResponseSchema
from app.models.network_health import NetworkHealthSchema

router = APIRouter(prefix="/me/network-health", tags=["network-health"])

ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    status.HTTP_401_UNAUTHORIZED: {
        "model": ErrorResponseSchema,
        "description": "Authentication or development persona is unavailable.",
    },
    status.HTTP_422_UNPROCESSABLE_CONTENT: {
        "model": ErrorResponseSchema,
        "description": "The development persona header is invalid.",
    },
    status.HTTP_500_INTERNAL_SERVER_ERROR: {
        "model": ErrorResponseSchema,
        "description": "Unexpected safe server error.",
    },
}

_RECONNECT_DUE_DAYS = 60


@router.get(
    "",
    response_model=NetworkHealthSchema,
    responses=ERROR_RESPONSES,
    summary="Get network health summary for the current user",
)
def get_network_health(
    current_person_id: CurrentPersonId,
    session: DatabaseSession,
) -> NetworkHealthSchema:
    profiles = SqlAlchemyRelationshipProfileRepository(session).list_all()
    now = datetime.now(UTC)

    relevant = [p for p in profiles if current_person_id in (p.pair.person_a_id, p.pair.person_b_id)]

    total = len(relevant)
    active_count = sum(
        1 for p in relevant if p.state in (RelationshipState.ACTIVE, RelationshipState.CLOSE, RelationshipState.RECONNECTED)
    )
    close_count = sum(
        1 for p in relevant if p.state == RelationshipState.CLOSE
    )
    dormant_count = sum(
        1 for p in relevant if p.state == RelationshipState.DORMANT
    )
    weak_tie_count = sum(
        1 for p in relevant if p.state == RelationshipState.WEAK
    )
    active_ratio = active_count / total if total > 0 else 0.0

    reconnect_due = sum(
        1 for p in relevant
        if p.last_meaningful_interaction_at is not None
        and (now - p.last_meaningful_interaction_at) > timedelta(days=_RECONNECT_DUE_DAYS)
    )

    renewal_count = sum(
        1 for p in relevant
        if p.state == RelationshipState.RECONNECTED
        and (now - p.calculated_at) < timedelta(days=90)
    )

    avg_strength = (
        sum(p.relationship_strength for p in relevant) / total if total > 0 else 0.0
    )
    avg_reciprocity = (
        sum(p.reciprocity for p in relevant) / total if total > 0 else 0.0
    )
    avg_channel_diversity = (
        sum(p.channel_diversity for p in relevant) / total if total > 0 else 0.0
    )

    return NetworkHealthSchema(
        total_connections=total,
        active_count=active_count,
        close_count=close_count,
        dormant_count=dormant_count,
        weak_tie_count=weak_tie_count,
        active_ratio=round(active_ratio, 3),
        reconnect_due_count=reconnect_due,
        renewal_count=renewal_count,
        avg_relationship_strength=round(avg_strength, 3),
        avg_reciprocity=round(avg_reciprocity, 3),
        avg_channel_diversity=round(avg_channel_diversity, 3),
    )
