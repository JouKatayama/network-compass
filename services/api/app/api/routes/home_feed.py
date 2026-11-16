from typing import Any

from fastapi import APIRouter, status

from app.api.dependencies import CurrentPersonId, DatabaseSession
from app.application.home_feed import HomeFeedQueryService
from app.infrastructure.persistence.repositories import (
    SqlAlchemyFactRepository,
    SqlAlchemyRelationshipProfileRepository,
)
from app.models.errors import ErrorResponseSchema
from app.models.home_feed import (
    HomeFeedResponseSchema,
    NetworkInsightSchema,
    NetworkUpdateItemSchema,
    NetworkUpdatePersonSchema,
)

router = APIRouter(prefix="/me/home-feed", tags=["home"])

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


@router.get(
    "",
    response_model=HomeFeedResponseSchema,
    responses=ERROR_RESPONSES,
    summary="Get network updates and insight for the home feed",
)
def get_home_feed(
    current_person_id: CurrentPersonId,
    session: DatabaseSession,
) -> HomeFeedResponseSchema:
    service = HomeFeedQueryService(
        SqlAlchemyFactRepository(session),
        SqlAlchemyRelationshipProfileRepository(session),
    )
    updates, insight = service.get_for_current_user(current_person_id)

    return HomeFeedResponseSchema(
        network_updates=tuple(
            NetworkUpdateItemSchema(
                type=enriched.item.type,
                person=NetworkUpdatePersonSchema(
                    person_id=enriched.item.person_id,
                    display_name=enriched.display_name,
                    role=enriched.role,
                    avatar_url=enriched.avatar_url,
                ),
                occurred_at=enriched.item.occurred_at,
                label=enriched.item.label,
            )
            for enriched in updates
        ),
        insight=NetworkInsightSchema(
            text=insight.text,
            active_count=insight.active_count,
            dormant_count=insight.dormant_count,
        ),
    )
