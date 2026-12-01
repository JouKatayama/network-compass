from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, status

from app.api.dependencies import CurrentPersonId, DatabaseSession
from app.api.errors import ApiError
from app.application.insights import InsightsQueryService
from app.application.network_gap import NetworkGapQueryService
from app.domain.enums import CollaborationOutcomeType
from app.domain.insights import NOTICE as INSIGHTS_NOTICE
from app.infrastructure.database import transaction_boundary
from app.infrastructure.persistence.repositories import (
    _VIEW_WINDOW_DAYS,
    CollaborationOutcomeRepository,
    ProfileViewRepository,
    SqlAlchemyFactRepository,
    SqlAlchemyRelationshipProfileRepository,
)
from app.models.insights import InsightActionSchema, InsightSchema, InsightsResponseSchema
from app.models.my_skills import (
    AddSkillRequestSchema,
    MySkillSchema,
    MySkillsResponseSchema,
    ToggleSkillVisibilitySchema,
)
from app.models.network_gap import NetworkGapItemSchema, NetworkGapResponseSchema
from app.models.people import PersonIdentitySchema
from app.models.profile_views import (
    ProfileViewerSchema,
    ProfileViewSharingSchema,
    ProfileViewsResponseSchema,
)
from app.models.project_compatibility import (
    CollaborationOutcomeRequestSchema,
    CollaborationOutcomeResponseSchema,
)

router = APIRouter(prefix="/me", tags=["me"])


@router.get("", response_model=PersonIdentitySchema, summary="Get the current user's identity")
def get_me(current_person_id: CurrentPersonId, session: DatabaseSession) -> PersonIdentitySchema:
    repo = SqlAlchemyFactRepository(session)
    for person in repo.list_people():
        if person.id == current_person_id:
            org = None
            for unit in repo.list_organization_units():
                if unit.id == person.primary_organization_unit_id:
                    from app.models.people import NamedContextSchema

                    org = NamedContextSchema(id=unit.id, name=unit.name)
                    break
            return PersonIdentitySchema(
                person_id=person.id,
                display_name=person.display_name,
                role=person.role,
                organization=org,
                location=person.location,
                avatar_url=person.avatar_url,
            )
    from fastapi import status

    from app.api.errors import ApiError

    raise ApiError(status.HTTP_404_NOT_FOUND, "PERSON_NOT_FOUND", "Current user not found.")


@router.get(
    "/network-gaps",
    response_model=NetworkGapResponseSchema,
    summary="Get network gap analysis for the current user",
)
def get_network_gaps(
    current_person_id: CurrentPersonId, session: DatabaseSession
) -> NetworkGapResponseSchema:
    fact_repo = SqlAlchemyFactRepository(session)
    profile_repo = SqlAlchemyRelationshipProfileRepository(session)
    service = NetworkGapQueryService(
        fact_reader=fact_repo,
        profile_reader=profile_repo,
    )
    report = service.get_gaps(current_person_id)
    return NetworkGapResponseSchema(
        gaps=[
            NetworkGapItemSchema(
                gap_type=item.gap_type,
                label=item.label,
                severity=item.severity,
            )
            for item in report.gaps
        ]
    )


@router.get(
    "/insights",
    response_model=InsightsResponseSchema,
    summary="Get insights for the current user only (nothing is stored; shown to nobody else)",
)
def get_insights(
    current_person_id: CurrentPersonId, session: DatabaseSession
) -> InsightsResponseSchema:
    service = InsightsQueryService(
        SqlAlchemyFactRepository(session), SqlAlchemyRelationshipProfileRepository(session)
    )
    return InsightsResponseSchema(
        items=[
            InsightSchema(
                insight_id=item.insight_id,
                kind=item.kind.value,
                headline=item.headline,
                basis=item.basis,
                action=InsightActionSchema(
                    kind=item.action.kind.value,
                    label=item.action.label,
                    organization_id=item.action.organization_id,
                ),
            )
            for item in service.get_for_current_user(current_person_id)
        ],
        notice=INSIGHTS_NOTICE,
    )


@router.get(
    "/skills",
    response_model=MySkillsResponseSchema,
    summary="Get the current user's self-declared skills",
)
def get_my_skills(
    current_person_id: CurrentPersonId,
    session: DatabaseSession,
) -> MySkillsResponseSchema:
    repo = SqlAlchemyFactRepository(session)
    skills_by_id = {s.id: s for s in repo.list_skills()}
    return MySkillsResponseSchema(
        skills=[
            MySkillSchema(
                skill_id=ps.skill_id,
                name=skills_by_id[ps.skill_id].name,
                declared_at=ps.declared_at,
                is_public=ps.is_public,
            )
            for ps in repo.list_person_skills_for(current_person_id)
            if ps.skill_id in skills_by_id
        ]
    )


@router.post(
    "/skills",
    response_model=MySkillSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Add a skill to the current user's profile",
)
def add_my_skill(
    request: AddSkillRequestSchema,
    current_person_id: CurrentPersonId,
    session: DatabaseSession,
) -> MySkillSchema:
    repo = SqlAlchemyFactRepository(session)
    skills_by_id = {s.id: s for s in repo.list_skills()}
    if request.skill_id not in skills_by_id:
        raise ApiError(status.HTTP_404_NOT_FOUND, "SKILL_NOT_FOUND", "Skill not found.")
    now = datetime.now(UTC)
    with transaction_boundary(session):
        repo.add_person_skill(current_person_id, request.skill_id, now)
    return MySkillSchema(
        skill_id=request.skill_id,
        name=skills_by_id[request.skill_id].name,
        declared_at=now,
        is_public=False,
    )


@router.patch(
    "/skills/{skill_id}",
    response_model=MySkillSchema,
    summary="Toggle public visibility of a self-declared skill (Layer B opt-in)",
)
def toggle_my_skill_visibility(
    skill_id: UUID,
    request: ToggleSkillVisibilitySchema,
    current_person_id: CurrentPersonId,
    session: DatabaseSession,
) -> MySkillSchema:
    repo = SqlAlchemyFactRepository(session)
    skills_by_id = {s.id: s for s in repo.list_skills()}
    if skill_id not in skills_by_id:
        raise ApiError(status.HTTP_404_NOT_FOUND, "SKILL_NOT_FOUND", "Skill not found.")
    with transaction_boundary(session):
        repo.toggle_person_skill_visibility(
            current_person_id, skill_id, is_public=request.is_public
        )
    return MySkillSchema(
        skill_id=skill_id,
        name=skills_by_id[skill_id].name,
        declared_at=datetime.now(UTC),
        is_public=request.is_public,
    )


@router.delete(
    "/skills/{skill_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a skill from the current user's profile",
)
def remove_my_skill(
    skill_id: UUID,
    current_person_id: CurrentPersonId,
    session: DatabaseSession,
) -> None:
    repo = SqlAlchemyFactRepository(session)
    with transaction_boundary(session):
        repo.remove_person_skill(current_person_id, skill_id)


@router.get(
    "/profile-views",
    response_model=ProfileViewsResponseSchema,
    summary="Get recent viewers of the current user's profile (visible only to self)",
)
def get_profile_views(
    current_person_id: CurrentPersonId,
    session: DatabaseSession,
) -> ProfileViewsResponseSchema:
    view_repo = ProfileViewRepository(session)
    if not view_repo.is_sharing(current_person_id):
        return ProfileViewsResponseSchema(
            viewers=[], window_days=_VIEW_WINDOW_DAYS, sharing_enabled=False
        )
    fact_repo = SqlAlchemyFactRepository(session)
    people_by_id = {p.id: p for p in fact_repo.list_people()}
    org_by_id = {u.id: u for u in fact_repo.list_organization_units()}

    recent = view_repo.list_recent_viewers(current_person_id)
    viewers: list[ProfileViewerSchema] = []
    for viewer_id, viewed_at in recent:
        person = people_by_id.get(viewer_id)
        if person is None:
            continue
        org = (
            org_by_id.get(person.primary_organization_unit_id)
            if person.primary_organization_unit_id
            else None
        )
        from app.models.people import NamedContextSchema

        viewers.append(
            ProfileViewerSchema(
                viewer=PersonIdentitySchema(
                    person_id=person.id,
                    display_name=person.display_name,
                    role=person.role,
                    organization=NamedContextSchema(id=org.id, name=org.name) if org else None,
                    location=person.location,
                    avatar_url=person.avatar_url,
                ),
                viewed_at=viewed_at,
            )
        )
    return ProfileViewsResponseSchema(
        viewers=viewers, window_days=_VIEW_WINDOW_DAYS, sharing_enabled=True
    )


@router.get(
    "/profile-view-sharing",
    response_model=ProfileViewSharingSchema,
    summary="Whether the current user shares profile views with people who share theirs",
)
def get_profile_view_sharing(
    current_person_id: CurrentPersonId,
    session: DatabaseSession,
) -> ProfileViewSharingSchema:
    return ProfileViewSharingSchema(
        enabled=ProfileViewRepository(session).is_sharing(current_person_id)
    )


@router.put(
    "/profile-view-sharing",
    response_model=ProfileViewSharingSchema,
    summary="Agree, or stop agreeing, to see and be seen by others who agree (off by default)",
)
def put_profile_view_sharing(
    request: ProfileViewSharingSchema,
    current_person_id: CurrentPersonId,
    session: DatabaseSession,
) -> ProfileViewSharingSchema:
    with transaction_boundary(session):
        ProfileViewRepository(session).set_sharing(
            current_person_id, enabled=request.enabled, at=datetime.now(UTC)
        )
    return ProfileViewSharingSchema(enabled=request.enabled)


@router.post(
    "/collaboration-outcomes",
    response_model=CollaborationOutcomeResponseSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Record a collaboration outcome event (e.g. team accepted)",
)
def post_collaboration_outcome(
    request: CollaborationOutcomeRequestSchema,
    current_person_id: CurrentPersonId,
    session: DatabaseSession,
) -> CollaborationOutcomeResponseSchema:
    try:
        CollaborationOutcomeType(request.event_type)
    except ValueError:
        raise ApiError(
            status.HTTP_400_BAD_REQUEST,
            "INVALID_EVENT_TYPE",
            f"Unknown event type: {request.event_type}",
        ) from None

    repo = CollaborationOutcomeRepository(session)
    event_id = uuid4()
    recorded_at = datetime.now(UTC)

    with transaction_boundary(session):
        repo.add(
            event_id=event_id,
            actor_person_id=current_person_id,
            event_type=request.event_type,
            team_member_ids=list(request.team_member_ids),
            context_skill_ids=list(request.context_skill_ids),
            preferred_location=request.preferred_location,
            team_id=request.team_id,
            recorded_at=recorded_at,
        )

    return CollaborationOutcomeResponseSchema(
        event_id=event_id,
        recorded_at=recorded_at,
    )
