from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Query, Response, status

from app.api.dependencies import CurrentPersonId, DatabaseSession, Measurement
from app.api.errors import ApiError
from app.application.recommendations import PersonalRecommendationQueryService
from app.domain.enums import RecommendationType
from app.domain.recommendation_feedback import RecommendationFeedbackEvent
from app.infrastructure.database import transaction_boundary
from app.infrastructure.persistence.repositories import (
    RecommendationFeedbackRepository,
    SqlAlchemyFactRepository,
    SqlAlchemyRelationshipProfileRepository,
)
from app.models.errors import ErrorResponseSchema
from app.models.recommendations import (
    RecommendationFeedbackRequestSchema,
    RecommendationFeedbackResponseSchema,
    RecommendationPersonSchema,
    RecommendationSchema,
    RecommendationsResponseSchema,
)

router = APIRouter(prefix="/me/recommendations", tags=["recommendations"])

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

FEEDBACK_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    **ERROR_RESPONSES,
    status.HTTP_400_BAD_REQUEST: {
        "model": ErrorResponseSchema,
        "description": "The subject person is the current user.",
    },
    status.HTTP_404_NOT_FOUND: {
        "model": ErrorResponseSchema,
        "description": "The subject person was not found.",
    },
    status.HTTP_409_CONFLICT: {
        "model": ErrorResponseSchema,
        "description": "The client_request_id was reused with different content.",
    },
}

FEEDBACK_RESPONSES = {
    **FEEDBACK_ERROR_RESPONSES,
    status.HTTP_200_OK: {
        "model": RecommendationFeedbackResponseSchema,
        "description": "The same feedback request was replayed.",
    },
}


@router.get(
    "",
    response_model=RecommendationsResponseSchema,
    response_model_exclude_none=True,
    responses=ERROR_RESPONSES,
    summary="Get personalized reconnect recommendations for the current user",
)
def get_recommendations(
    current_person_id: CurrentPersonId,
    session: DatabaseSession,
    measurement: Measurement,
    type: str | None = Query(
        default=None, description="Filter by recommendation type (e.g. 'investment')"
    ),
    limit: int = Query(
        default=3,
        ge=1,
        le=6,
        description="How many to return per kind (reconnect, discover, investment).",
    ),
    skill: str | None = Query(
        default=None,
        min_length=1,
        max_length=100,
        description="Investment only: keep people who made this skill public. Not stored.",
    ),
) -> RecommendationsResponseSchema:
    service = PersonalRecommendationQueryService(
        SqlAlchemyFactRepository(session),
        SqlAlchemyRelationshipProfileRepository(session),
        feedback_reader=RecommendationFeedbackRepository(session),
    )

    if type == "investment":
        recommended = service.get_investment_for_current_user(
            current_person_id, limit=limit, skill_name=skill
        )
    else:
        recommended = service.get_for_current_user(current_person_id, limit=limit)
    recommended = tuple(measurement.recommendations_for(current_person_id, recommended))

    return RecommendationsResponseSchema(
        items=tuple(
            RecommendationSchema(
                person=RecommendationPersonSchema(
                    person_id=item.recommendation.person_id,
                    display_name=item.display_name,
                    role=item.role,
                    organization_id=item.organization_id,
                    organization_name=item.organization_name,
                    location=item.location,
                    avatar_url=item.avatar_url,
                    skill_names=list(item.skill_names),
                ),
                category=item.recommendation.category,
                reason_code=item.recommendation.reason_code,
                reason_text=item.recommendation.reason_text,
                last_contact_at=item.recommendation.last_contact_at,
                relationship_state=item.recommendation.relationship_state,
                historical_depth=(
                    item.recommendation.historical_depth
                    if item.recommendation.category == RecommendationType.RECONNECT
                    else None
                ),
            )
            for item in recommended
        ),
    )


@router.post(
    "/feedback",
    response_model=RecommendationFeedbackResponseSchema,
    responses=FEEDBACK_RESPONSES,
    status_code=status.HTTP_201_CREATED,
    summary="Record user feedback on a recommendation",
)
def post_recommendation_feedback(
    request: RecommendationFeedbackRequestSchema,
    response: Response,
    current_person_id: CurrentPersonId,
    session: DatabaseSession,
) -> RecommendationFeedbackResponseSchema:
    if request.subject_person_id == current_person_id:
        raise ApiError(
            status.HTTP_400_BAD_REQUEST,
            "SELF_FEEDBACK",
            "Cannot record feedback for yourself.",
        )

    fact_repo = SqlAlchemyFactRepository(session)
    if fact_repo.get_person(request.subject_person_id) is None:
        raise ApiError(
            status.HTTP_404_NOT_FOUND,
            "PERSON_NOT_FOUND",
            "The requested person was not found.",
        )

    feedback_repo = RecommendationFeedbackRepository(session)
    existing = feedback_repo.find_by_idempotency_key(current_person_id, request.client_request_id)

    if existing is not None:
        if (
            existing.subject_person_id != request.subject_person_id
            or existing.category != request.category
            or existing.reason_code != request.reason_code
            or existing.feedback_type != request.feedback_type
        ):
            raise ApiError(
                status.HTTP_409_CONFLICT,
                "IDEMPOTENCY_CONFLICT",
                "This feedback request was already used with different details.",
            )
        response.status_code = status.HTTP_200_OK
        return RecommendationFeedbackResponseSchema(
            feedback_id=existing.id,
            subject_person_id=existing.subject_person_id,
            feedback_type=existing.feedback_type,
            occurred_at=existing.occurred_at,
            replayed=True,
        )

    now = datetime.now(UTC)
    event = RecommendationFeedbackEvent(
        id=uuid4(),
        current_person_id=current_person_id,
        subject_person_id=request.subject_person_id,
        category=request.category,
        reason_code=request.reason_code,
        feedback_type=request.feedback_type,
        occurred_at=now,
        client_request_id=request.client_request_id,
    )

    with transaction_boundary(session):
        feedback_repo.add(event)

    return RecommendationFeedbackResponseSchema(
        feedback_id=event.id,
        subject_person_id=event.subject_person_id,
        feedback_type=event.feedback_type,
        occurred_at=event.occurred_at,
    )
