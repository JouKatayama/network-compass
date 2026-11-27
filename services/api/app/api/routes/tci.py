"""Team Context Intelligence routes (ADR-017 Slice 1). Registered only when the flag is on.

Read-only. Identity is a demo-grade claim in two headers, as in TSTE and DFI, and production stays
closed until a verified identity exists (ADR-016). A project that does not exist and a project the
caller is not in get the same answer, so no response says which projects exist.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, status
from pydantic import BaseModel, ValidationError

from app.api.auth_gate import authenticate, pick_role
from app.api.dependencies import DatabaseSession
from app.api.errors import ApiError
from app.auth.modes import effective_auth_mode
from app.infrastructure.persistence.tci import SqlAlchemyTciAuditStore
from app.settings import ApiSettings
from app.tci.application.access import AccessDeniedError, AccessGate
from app.tci.application.service import ContextService, NotVisibleError
from app.tci.domain.fixtures import SYNTHETIC_TCI_V1
from app.tci.domain.governance import Actor, TciAction, TciAuditEvent, TciRole
from app.tci.domain.views import BriefView, Explanation, ProjectList, RecommendationList

router = APIRouter(prefix="/tci", tags=["tci"])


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


def get_service(gate: Gate) -> ContextService:
    return ContextService(SYNTHETIC_TCI_V1, gate)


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


@router.get("/me/projects", response_model=ProjectList)
def my_projects(service: Service) -> ProjectList:
    try:
        return service.projects()
    except AccessDeniedError:
        raise _forbidden() from None


@router.get("/projects/{project_id}/brief", response_model=BriefView)
def project_brief(project_id: str, service: Service) -> BriefView:
    try:
        return service.brief(project_id)
    except AccessDeniedError:
        raise _forbidden() from None
    except NotVisibleError:
        raise _not_found() from None


@router.get("/projects/{project_id}/recommendations", response_model=RecommendationList)
def project_recommendations(project_id: str, service: Service) -> RecommendationList:
    try:
        return service.recommendations(project_id)
    except AccessDeniedError:
        raise _forbidden() from None
    except NotVisibleError:
        raise _not_found() from None


@router.get("/recommendations/{recommendation_id}/explanation", response_model=Explanation)
def recommendation_explanation(recommendation_id: str, service: Service) -> Explanation:
    try:
        return service.explanation(recommendation_id)
    except AccessDeniedError:
        raise _forbidden() from None
    except NotVisibleError:
        raise _not_found() from None


@router.get("/audit", response_model=AuditResponse)
def list_audit(gate: Gate, limit: Annotated[int, Query(ge=1, le=200)] = 100) -> AuditResponse:
    try:
        gate.require(TciAction.VIEW_AUDIT, detail="audit")
    except AccessDeniedError:
        raise _forbidden() from None
    return AuditResponse(events=list(gate.recent(limit)))
