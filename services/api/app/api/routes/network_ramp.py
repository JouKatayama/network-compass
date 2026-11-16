from typing import Any

from fastapi import APIRouter, status

from app.api.dependencies import CurrentPersonId, DatabaseSession
from app.application.network_ramp import NetworkRampQueryService
from app.infrastructure.persistence.repositories import (
    SqlAlchemyFactRepository,
    SqlAlchemyRelationshipProfileRepository,
)
from app.models.errors import ErrorResponseSchema
from app.models.network_ramp import (
    NetworkRampResponseSchema,
    RampPersonSchema,
    RampRecommendationSchema,
)

router = APIRouter(prefix="/me/network-ramp", tags=["ramp"])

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
    response_model=NetworkRampResponseSchema,
    responses=ERROR_RESPONSES,
    summary="Get Network Ramp phase and recommendations for new joiners",
)
def get_network_ramp(
    current_person_id: CurrentPersonId,
    session: DatabaseSession,
) -> NetworkRampResponseSchema:
    service = NetworkRampQueryService(
        SqlAlchemyFactRepository(session),
        SqlAlchemyRelationshipProfileRepository(session),
    )
    result = service.get_network_ramp(current_person_id)

    return NetworkRampResponseSchema(
        eligible=result.eligible,
        phase=result.phase,
        phase_label=result.phase_label,
        recommendations=tuple(
            RampRecommendationSchema(
                person=RampPersonSchema(
                    person_id=rec.person.id,
                    display_name=rec.person.display_name,
                    role=rec.person.role,
                    avatar_url=rec.person.avatar_url,
                ),
                reason_codes=rec.reason_codes,
                score=rec.score,
            )
            for rec in result.recommendations
        ),
        insight=result.insight,
    )
