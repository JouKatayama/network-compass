"""Growth Studio routes (ADR-022 P-1). Registered only when the flag is on.

Everything answers for the caller alone: there is no route that names another member, and none
that lists everyone. The caller's own profile can be read, written, exported and deleted, and
nothing else is possible. Identity is a demo-grade claim in two headers outside production, and
production stays closed until a verified identity exists (ADR-016). Nothing is sent anywhere.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, Response, status
from pydantic import BaseModel, ValidationError

from app.api.auth_gate import authenticate, pick_role
from app.api.dependencies import DatabaseSession
from app.api.errors import ApiError
from app.auth.modes import effective_auth_mode
from app.growth.application.access import AccessDeniedError, AccessGate
from app.growth.application.service import GrowthService
from app.growth.domain.governance import Actor, GrowthAction, GrowthAuditEvent, GrowthRole
from app.growth.domain.profile import GrowthExport, GrowthProfile, GrowthView, ProfileBody
from app.infrastructure.persistence.growth import (
    SqlAlchemyGrowthAuditStore,
    SqlAlchemyGrowthProfileStore,
)
from app.settings import ApiSettings

router = APIRouter(prefix="/growth", tags=["growth"])


def get_gate(
    request: Request,
    session: DatabaseSession,
    role: Annotated[
        str | None,
        Header(alias="X-Growth-Role", description="Demo role: member or admin.", max_length=16),
    ] = None,
    actor_id: Annotated[
        str | None,
        Header(alias="X-Growth-Actor", description="Pseudonymous actor id.", max_length=64),
    ] = None,
) -> AccessGate:
    """The verified identity (oidc), or a demo claim outside production. No role is assumed."""
    settings: ApiSettings = request.app.state.settings
    mode = effective_auth_mode(settings, settings.growth_auth)
    if mode is None:
        raise ApiError(
            status.HTTP_401_UNAUTHORIZED,
            "GROWTH_AUTH_NOT_CONFIGURED",
            "Growth authentication is not configured for this environment.",
        )
    if mode == "oidc":
        identity = authenticate(request, prefix="GROWTH")
        granted = pick_role(identity, dict(settings.growth_role_map), role, prefix="GROWTH")
        try:
            verified = Actor(role=GrowthRole(granted), actor_id=identity.subject)
        except (ValueError, ValidationError):
            raise ApiError(
                status.HTTP_403_FORBIDDEN,
                "GROWTH_ROLE_NOT_GRANTED",
                "That role is not available.",
            ) from None
        return AccessGate(SqlAlchemyGrowthAuditStore(session), verified)
    if not role or not actor_id:
        raise ApiError(
            status.HTTP_401_UNAUTHORIZED,
            "GROWTH_IDENTITY_REQUIRED",
            "A role and an actor id are required.",
        )
    try:
        actor = Actor(role=GrowthRole(role), actor_id=actor_id)
    except (ValueError, ValidationError):
        raise ApiError(
            status.HTTP_400_BAD_REQUEST,
            "GROWTH_ROLE_INVALID",
            "The growth role or actor is invalid.",
        ) from None
    return AccessGate(SqlAlchemyGrowthAuditStore(session), actor)


Gate = Annotated[AccessGate, Depends(get_gate)]


def get_service(gate: Gate, session: DatabaseSession) -> GrowthService:
    return GrowthService(gate, SqlAlchemyGrowthProfileStore(session))


Service = Annotated[GrowthService, Depends(get_service)]


class AuditResponse(BaseModel):
    events: list[GrowthAuditEvent]


def _forbidden() -> ApiError:
    return ApiError(
        status.HTTP_403_FORBIDDEN,
        "GROWTH_FORBIDDEN",
        "This role is not allowed to perform this action.",
    )


@router.get("/me/profile", response_model=GrowthView)
def view_profile(service: Service) -> GrowthView:
    try:
        return service.view()
    except AccessDeniedError:
        raise _forbidden() from None


@router.put("/me/profile", response_model=GrowthProfile)
def save_profile(body: ProfileBody, service: Service) -> GrowthProfile:
    try:
        return service.save(body)
    except AccessDeniedError:
        raise _forbidden() from None


@router.delete("/me/profile", status_code=status.HTTP_204_NO_CONTENT)
def delete_profile(service: Service) -> None:
    try:
        service.delete()
    except AccessDeniedError:
        raise _forbidden() from None


@router.get("/me/export", response_model=GrowthExport)
def export_profile(service: Service, response: Response) -> GrowthExport:
    try:
        exported = service.export()
        response.headers["Content-Disposition"] = 'attachment; filename="growth-export.json"'
        return exported
    except AccessDeniedError:
        raise _forbidden() from None


@router.get("/audit", response_model=AuditResponse)
def list_audit(gate: Gate, limit: Annotated[int, Query(ge=1, le=200)] = 100) -> AuditResponse:
    try:
        gate.require(GrowthAction.VIEW_AUDIT, detail="audit")
    except AccessDeniedError:
        raise _forbidden() from None
    return AuditResponse(events=list(gate.recent(limit)))
