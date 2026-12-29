"""Team Context Intelligence routes (ADR-017 Slices 1-2). Registered only when the flag is on.

Reads, plus a member's own feedback, display choice and 30-day plan. Nothing is sent anywhere.
Identity is a demo-grade claim in two headers, as in TSTE and DFI, and production stays closed
until a verified identity exists (ADR-016). A project that does not exist and a project the caller
is not in get the same answer, so no response says which projects exist.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Path, Query, Request, status
from pydantic import BaseModel, ValidationError

from app.api.auth_gate import authenticate, pick_role
from app.api.dependencies import DatabaseSession
from app.api.errors import ApiError
from app.auth.modes import effective_auth_mode
from app.infrastructure.persistence.tci import (
    SqlAlchemyTciAuditStore,
    SqlAlchemyTciFeedbackStore,
    SqlAlchemyTciOnboardingStore,
    SqlAlchemyTciPreferenceStore,
)
from app.settings import ApiSettings
from app.tci.application.access import AccessDeniedError, AccessGate
from app.tci.application.onboarding import OnboardingService, OwnItemLimitError
from app.tci.application.service import ContextService, NotVisibleError
from app.tci.domain.fixtures import SYNTHETIC_TCI_V1
from app.tci.domain.governance import Actor, TciAction, TciAuditEvent, TciRole
from app.tci.domain.onboarding import MAX_OWN_ITEMS, CheckBody, OnboardingPlan, OwnItemBody
from app.tci.domain.preferences import FeedbackBody, FeedbackEntry, FeedbackList, Settings
from app.tci.domain.views import (
    AssetLibrary,
    BriefView,
    Explanation,
    ProjectList,
    RecommendationList,
)

router = APIRouter(prefix="/tci", tags=["tci"])

# An ID in the path is at most 64 characters, as everything stored and audited is; a longer
# one is refused as invalid (422) instead of failing the audit record (NFR-SEC-18).
PathId = Annotated[str, Path(min_length=1, max_length=64)]


def get_gate(
    request: Request,
    session: DatabaseSession,
    role: Annotated[
        str | None,
        Header(
            alias="X-TCI-Role",
            description="Demo role: member or admin.",
            max_length=16,
        ),
    ] = None,
    actor_id: Annotated[
        str | None,
        Header(alias="X-TCI-Actor", description="Pseudonymous actor id.", max_length=64),
    ] = None,
) -> AccessGate:
    """The verified identity (oidc), or a demo claim outside production. No role is assumed."""
    settings: ApiSettings = request.app.state.settings
    mode = effective_auth_mode(settings, settings.tci_auth)
    if mode is None:
        raise ApiError(
            status.HTTP_401_UNAUTHORIZED,
            "TCI_AUTH_NOT_CONFIGURED",
            "TCI authentication is not configured for this environment.",
        )
    if mode == "oidc":
        identity = authenticate(request, prefix="TCI")
        granted = pick_role(identity, dict(settings.tci_role_map), role, prefix="TCI")
        try:
            verified = Actor(role=TciRole(granted), actor_id=identity.subject)
        except (ValueError, ValidationError):
            raise ApiError(
                status.HTTP_403_FORBIDDEN, "TCI_ROLE_NOT_GRANTED", "That role is not available."
            ) from None
        return AccessGate(SqlAlchemyTciAuditStore(session), verified)
    if not role or not actor_id:
        raise ApiError(
            status.HTTP_401_UNAUTHORIZED,
            "TCI_IDENTITY_REQUIRED",
            "A role and an actor id are required.",
        )
    try:
        actor = Actor(role=TciRole(role), actor_id=actor_id)
    except (ValueError, ValidationError):
        raise ApiError(
            status.HTTP_400_BAD_REQUEST, "TCI_ROLE_INVALID", "The TCI role or actor is invalid."
        ) from None
    return AccessGate(SqlAlchemyTciAuditStore(session), actor)


Gate = Annotated[AccessGate, Depends(get_gate)]


def get_service(gate: Gate, session: DatabaseSession) -> ContextService:
    return ContextService(
        SYNTHETIC_TCI_V1,
        gate,
        SqlAlchemyTciFeedbackStore(session),
        SqlAlchemyTciPreferenceStore(session),
    )


Service = Annotated[ContextService, Depends(get_service)]


class AuditResponse(BaseModel):
    events: list[TciAuditEvent]


def _forbidden() -> ApiError:
    return ApiError(
        status.HTTP_403_FORBIDDEN,
        "TCI_FORBIDDEN",
        "This role is not allowed to perform this action.",
    )


def _not_found() -> ApiError:
    return ApiError(status.HTTP_404_NOT_FOUND, "TCI_NOT_FOUND", "Nothing was found.")


@router.get("/me/assets", response_model=AssetLibrary)
def my_assets(service: Service) -> AssetLibrary:
    """UI-26: what the caller may reuse in their own projects. Metadata only, no files."""
    try:
        return service.assets()
    except AccessDeniedError:
        raise _forbidden() from None


@router.get("/me/projects", response_model=ProjectList)
def my_projects(service: Service) -> ProjectList:
    try:
        return service.projects()
    except AccessDeniedError:
        raise _forbidden() from None


@router.get("/projects/{project_id}/brief", response_model=BriefView)
def project_brief(project_id: PathId, service: Service) -> BriefView:
    try:
        return service.brief(project_id)
    except AccessDeniedError:
        raise _forbidden() from None
    except NotVisibleError:
        raise _not_found() from None


@router.get("/projects/{project_id}/recommendations", response_model=RecommendationList)
def project_recommendations(project_id: PathId, service: Service) -> RecommendationList:
    try:
        return service.recommendations(project_id)
    except AccessDeniedError:
        raise _forbidden() from None
    except NotVisibleError:
        raise _not_found() from None


@router.get("/recommendations/{recommendation_id}/explanation", response_model=Explanation)
def recommendation_explanation(recommendation_id: PathId, service: Service) -> Explanation:
    try:
        return service.explanation(recommendation_id)
    except AccessDeniedError:
        raise _forbidden() from None
    except NotVisibleError:
        raise _not_found() from None


@router.get("/projects/{project_id}/feedback", response_model=FeedbackList)
def project_feedback(project_id: PathId, service: Service) -> FeedbackList:
    try:
        return service.feedback(project_id)
    except AccessDeniedError:
        raise _forbidden() from None
    except NotVisibleError:
        raise _not_found() from None


@router.put("/recommendations/{recommendation_id}/feedback", response_model=FeedbackEntry)
def give_feedback(recommendation_id: PathId, body: FeedbackBody, service: Service) -> FeedbackEntry:
    try:
        return service.give_feedback(recommendation_id, body.label)
    except AccessDeniedError:
        raise _forbidden() from None
    except NotVisibleError:
        raise _not_found() from None


@router.delete(
    "/recommendations/{recommendation_id}/feedback", status_code=status.HTTP_204_NO_CONTENT
)
def withdraw_feedback(recommendation_id: PathId, service: Service) -> None:
    try:
        service.withdraw_feedback(recommendation_id)
    except AccessDeniedError:
        raise _forbidden() from None
    except NotVisibleError:
        raise _not_found() from None


@router.delete("/me/feedback", status_code=status.HTTP_204_NO_CONTENT)
def withdraw_all_feedback(service: Service) -> None:
    try:
        service.withdraw_all_feedback()
    except AccessDeniedError:
        raise _forbidden() from None


@router.get("/me/settings", response_model=Settings)
def my_settings(service: Service) -> Settings:
    try:
        return service.settings()
    except AccessDeniedError:
        raise _forbidden() from None


@router.put("/me/settings", response_model=Settings)
def save_my_settings(body: Settings, service: Service) -> Settings:
    try:
        return service.save_settings(body)
    except AccessDeniedError:
        raise _forbidden() from None


@router.get("/audit", response_model=AuditResponse)
def list_audit(gate: Gate, limit: Annotated[int, Query(ge=1, le=200)] = 100) -> AuditResponse:
    try:
        gate.require(TciAction.VIEW_AUDIT, detail="audit")
    except AccessDeniedError:
        raise _forbidden() from None
    return AuditResponse(events=list(gate.recent(limit)))


def get_onboarding_service(gate: Gate, session: DatabaseSession) -> OnboardingService:
    return OnboardingService(SYNTHETIC_TCI_V1, gate, SqlAlchemyTciOnboardingStore(session))


Onboarding = Annotated[OnboardingService, Depends(get_onboarding_service)]
OwnItemPath = Annotated[str, Path(pattern=r"^own-[0-9a-f]{16}$")]


def _limit_reached() -> ApiError:
    return ApiError(
        status.HTTP_409_CONFLICT,
        "TCI_ONBOARDING_LIMIT",
        f"You can add up to {MAX_OWN_ITEMS} items of your own to one project.",
    )


@router.get("/projects/{project_id}/onboarding", response_model=OnboardingPlan)
def project_onboarding(project_id: PathId, service: Onboarding) -> OnboardingPlan:
    try:
        return service.plan(project_id)
    except AccessDeniedError:
        raise _forbidden() from None
    except NotVisibleError:
        raise _not_found() from None


@router.put("/projects/{project_id}/onboarding/items/{item_id}", response_model=OnboardingPlan)
def tick_onboarding_item(
    project_id: PathId, item_id: PathId, body: CheckBody, service: Onboarding
) -> OnboardingPlan:
    try:
        return service.tick(project_id, item_id, body.done)
    except AccessDeniedError:
        raise _forbidden() from None
    except NotVisibleError:
        raise _not_found() from None


@router.put("/projects/{project_id}/onboarding/own-items/{item_id}", response_model=OnboardingPlan)
def save_own_onboarding_item(
    project_id: PathId, item_id: OwnItemPath, body: OwnItemBody, service: Onboarding
) -> OnboardingPlan:
    try:
        return service.put_own(project_id, item_id, body)
    except AccessDeniedError:
        raise _forbidden() from None
    except NotVisibleError:
        raise _not_found() from None
    except OwnItemLimitError:
        raise _limit_reached() from None


@router.delete(
    "/projects/{project_id}/onboarding/own-items/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_own_onboarding_item(
    project_id: PathId, item_id: OwnItemPath, service: Onboarding
) -> None:
    try:
        service.remove_own(project_id, item_id)
    except AccessDeniedError:
        raise _forbidden() from None
    except NotVisibleError:
        raise _not_found() from None


@router.delete("/projects/{project_id}/onboarding", status_code=status.HTTP_204_NO_CONTENT)
def reset_onboarding(project_id: PathId, service: Onboarding) -> None:
    try:
        service.reset(project_id)
    except AccessDeniedError:
        raise _forbidden() from None
    except NotVisibleError:
        raise _not_found() from None
