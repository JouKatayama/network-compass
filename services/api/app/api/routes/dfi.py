"""Decision Flow Intelligence routes (ADR-018 S1). Registered only when the feature flag is on.

Identity is a demo-grade claim in two headers, as in TSTE, and production stays closed until a
verified identity exists (ADR-016). Nothing here approves, notifies or writes to another system.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, status
from pydantic import BaseModel, ValidationError

from app.api.auth_gate import authenticate, pick_role
from app.api.dependencies import DatabaseSession
from app.api.errors import ApiError, safe_detail
from app.auth.modes import effective_auth_mode
from app.dfi.application.access import AccessDeniedError, AccessGate
from app.dfi.application.policy_copy_loader import load_policy_copy
from app.dfi.application.policy_views import (
    DelegationList,
    PolicyView,
    delegation_list,
    policy_view,
)
from app.dfi.application.service import JudgmentService, UnknownRequestError, UnknownTaskError
from app.dfi.application.views import (
    AgreementBody,
    DeclineBody,
    EscalationBody,
    NewJudgment,
    PlanBody,
    ReasonBody,
    RequestView,
    TaskView,
)
from app.dfi.domain.analytics import AnalyticsReport
from app.dfi.domain.enums import ReasonCode
from app.dfi.domain.fixtures import (
    SYNTHETIC_COPY_V1,
    SYNTHETIC_SOURCES_V1,
    SYNTHETIC_TASKS_V1,
)
from app.dfi.domain.flow import FlowError, JudgmentEvent
from app.dfi.domain.governance import Actor, DfiAction, DfiAuditEvent, DfiRole
from app.dfi.domain.policy_copy import PolicyCopy
from app.dfi.domain.request import RevisionContent
from app.dfi.domain.sources import SourceNotAvailableError, SourceView
from app.infrastructure.persistence.dfi import (
    SqlAlchemyDfiAuditStore,
    SqlAlchemyDfiEventStore,
    SqlAlchemyDfiRequestStore,
    SqlAlchemyDfiTaskPlanStore,
)
from app.settings import ApiSettings

router = APIRouter(prefix="/dfi", tags=["dfi"])
# Registered only when the analysis has its own flag on (ADR-018).
analytics_router = APIRouter(prefix="/dfi", tags=["dfi-analytics"])


def get_gate(
    request: Request,
    session: DatabaseSession,
    role: Annotated[
        str | None,
        Header(
            alias="X-DFI-Role",
            description="Demo role: member, pl, peer_reviewer, sponsor or admin.",
            max_length=16,
        ),
    ] = None,
    actor_id: Annotated[
        str | None,
        Header(alias="X-DFI-Actor", description="Pseudonymous actor id.", max_length=64),
    ] = None,
) -> AccessGate:
    """The verified identity (oidc), or a demo claim outside production. No role is assumed."""
    settings: ApiSettings = request.app.state.settings
    mode = effective_auth_mode(settings, settings.dfi_auth)
    if mode is None:
        raise ApiError(
            status.HTTP_401_UNAUTHORIZED,
            "DFI_AUTH_NOT_CONFIGURED",
            "DFI authentication is not configured for this environment.",
        )
    if mode == "oidc":
        identity = authenticate(request, prefix="DFI")
        granted = pick_role(identity, dict(settings.dfi_role_map), role, prefix="DFI")
        try:
            verified = Actor(role=DfiRole(granted), actor_id=identity.subject)
        except (ValueError, ValidationError):
            raise ApiError(
                status.HTTP_403_FORBIDDEN, "DFI_ROLE_NOT_GRANTED", "That role is not available."
            ) from None
        return AccessGate(SqlAlchemyDfiAuditStore(session), verified)
    if not role or not actor_id:
        raise ApiError(
            status.HTTP_401_UNAUTHORIZED,
            "DFI_IDENTITY_REQUIRED",
            "A role and an actor id are required.",
        )
    try:
        actor = Actor(role=DfiRole(role), actor_id=actor_id)
    except (ValueError, ValidationError):
        raise ApiError(
            status.HTTP_400_BAD_REQUEST, "DFI_ROLE_INVALID", "The DFI role or actor is invalid."
        ) from None
    return AccessGate(SqlAlchemyDfiAuditStore(session), actor)


Gate = Annotated[AccessGate, Depends(get_gate)]


def policy_copy_for(path: str) -> PolicyCopy:
    """The copy of the rules and the ledger to serve: the file if set, else the synthetic one.

    A file that cannot be read or checked raises, so the API does not start with other rules.
    """
    return load_policy_copy(Path(path)) if path else SYNTHETIC_COPY_V1


def get_service(request: Request, session: DatabaseSession, gate: Gate) -> JudgmentService:
    settings: ApiSettings = request.app.state.settings
    copy: PolicyCopy = request.app.state.dfi_policy_copy
    return JudgmentService(
        SqlAlchemyDfiRequestStore(session),
        SqlAlchemyDfiEventStore(session),
        copy.policy,
        gate,
        SYNTHETIC_SOURCES_V1,
        SYNTHETIC_TASKS_V1,
        copy.delegations,
        settings.dfi_min_cell,
        SqlAlchemyDfiTaskPlanStore(session),
    )


Service = Annotated[JudgmentService, Depends(get_service)]


class RequestListResponse(BaseModel):
    requests: list[RequestView]


class TaskListResponse(BaseModel):
    tasks: list[TaskView]


class SourceListResponse(BaseModel):
    sources: list[SourceView]


class HistoryResponse(BaseModel):
    events: list[JudgmentEvent]


class AuditResponse(BaseModel):
    events: list[DfiAuditEvent]


def _forbidden() -> ApiError:
    return ApiError(
        status.HTTP_403_FORBIDDEN,
        "DFI_FORBIDDEN",
        "This role is not allowed to perform this action.",
    )


def _not_found() -> ApiError:
    return ApiError(
        status.HTTP_404_NOT_FOUND, "DFI_REQUEST_NOT_FOUND", "The judgment request was not found."
    )


def _flow(error: FlowError) -> ApiError:
    code = status.HTTP_403_FORBIDDEN if error.code is ReasonCode.ACTOR_NOT_PERMITTED else 409
    return ApiError(code, f"DFI_{error.code.name}", safe_detail(error))


@contextmanager
def translated() -> Iterator[None]:
    """A refusal never says more than the code: not allowed, not found, or not in this state."""
    try:
        yield
    except AccessDeniedError:
        raise _forbidden() from None
    except UnknownRequestError:
        raise _not_found() from None
    except UnknownTaskError:
        raise ApiError(
            status.HTTP_404_NOT_FOUND, "DFI_TASK_NOT_FOUND", "The task was not found."
        ) from None
    except FlowError as error:
        raise _flow(error) from None
    except SourceNotAvailableError:
        raise ApiError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "DFI_SOURCE_NOT_AVAILABLE",
            "A source is not available to you.",
        ) from None
    except ValueError as error:
        raise ApiError(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "DFI_INVALID_REQUEST", safe_detail(error)
        ) from None


@router.post("/requests", response_model=RequestView, status_code=status.HTTP_201_CREATED)
def create_request(body: NewJudgment, service: Service) -> RequestView:
    with translated():
        return service.create(body)


@router.get("/requests", response_model=RequestListResponse)
def list_requests(service: Service) -> RequestListResponse:
    with translated():
        return RequestListResponse(requests=list(service.inbox()))


@router.get("/tasks", response_model=TaskListResponse)
def list_tasks(service: Service, project_ref: str | None = None) -> TaskListResponse:
    with translated():
        return TaskListResponse(tasks=list(service.tasks(project_ref)))


@router.post("/tasks/{task_id}/plan", response_model=TaskView)
def plan_task(task_id: str, body: PlanBody, service: Service) -> TaskView:
    """Only the PL: what the task depends on, the level it needs, and by when."""
    with translated():
        return service.plan_task(task_id, body)


@router.post("/tasks/{task_id}/plan/clear", response_model=TaskView)
def clear_task_plan(task_id: str, service: Service) -> TaskView:
    with translated():
        return service.clear_plan(task_id)


@router.get("/sources", response_model=SourceListResponse)
def list_sources(service: Service) -> SourceListResponse:
    with translated():
        return SourceListResponse(sources=list(service.readable_sources()))


@router.get("/requests/{request_id}", response_model=RequestView)
def get_request(request_id: str, service: Service) -> RequestView:
    with translated():
        return service.get(request_id)


@router.get("/requests/{request_id}/history", response_model=HistoryResponse)
def get_history(request_id: str, service: Service) -> HistoryResponse:
    with translated():
        return HistoryResponse(events=list(service.history(request_id)))


@router.post("/requests/{request_id}/submit", response_model=RequestView)
def submit_request(request_id: str, service: Service) -> RequestView:
    with translated():
        return service.submit(request_id)


@router.post("/requests/{request_id}/withdraw", response_model=RequestView)
def withdraw_request(request_id: str, service: Service) -> RequestView:
    with translated():
        return service.withdraw(request_id)


@router.post("/requests/{request_id}/cancel", response_model=RequestView)
def cancel_request(request_id: str, service: Service) -> RequestView:
    with translated():
        return service.cancel(request_id)


@router.post("/requests/{request_id}/resubmit", response_model=RequestView)
def resubmit_request(request_id: str, body: RevisionContent, service: Service) -> RequestView:
    with translated():
        return service.resubmit(request_id, body)


@router.post("/requests/{request_id}/request-info", response_model=RequestView)
def request_info(request_id: str, body: ReasonBody, service: Service) -> RequestView:
    with translated():
        return service.request_information(request_id, body.reason)


@router.post("/requests/{request_id}/record-agreement", response_model=RequestView)
def record_agreement(request_id: str, body: AgreementBody, service: Service) -> RequestView:
    with translated():
        return service.record_agreement(request_id, body.expected_revision)


@router.post("/requests/{request_id}/record-decline", response_model=RequestView)
def record_decline(request_id: str, body: DeclineBody, service: Service) -> RequestView:
    with translated():
        return service.record_decline(request_id, body.expected_revision, body.reason)


@router.post("/requests/{request_id}/escalate", response_model=RequestView)
def escalate_request(request_id: str, body: EscalationBody, service: Service) -> RequestView:
    with translated():
        return service.escalate(request_id, body.reason)


@router.get("/policies", response_model=PolicyView)
def get_policies(gate: Gate, request: Request) -> PolicyView:
    """The versioned rules, read-only. Nothing can be changed here."""
    try:
        gate.require(DfiAction.VIEW_POLICY, detail="policy")
    except AccessDeniedError:
        raise _forbidden() from None
    copy: PolicyCopy = request.app.state.dfi_policy_copy
    return policy_view(copy.policy, datetime.now(UTC).date(), copy.source)


@router.get("/delegations", response_model=DelegationList)
def get_delegations(gate: Gate, request: Request) -> DelegationList:
    """Who may review in someone's place, from the ledger. Read-only."""
    try:
        gate.require(DfiAction.VIEW_DELEGATIONS, detail="delegations")
    except AccessDeniedError:
        raise _forbidden() from None
    copy: PolicyCopy = request.app.state.dfi_policy_copy
    return delegation_list(copy.delegations, datetime.now(UTC), copy.source)


@router.get("/audit", response_model=AuditResponse)
def list_audit(gate: Gate, limit: Annotated[int, Query(ge=1, le=200)] = 100) -> AuditResponse:
    try:
        gate.require(DfiAction.VIEW_AUDIT, detail="audit")
    except AccessDeniedError:
        raise _forbidden() from None
    return AuditResponse(events=list(gate.recent(limit)))


@analytics_router.get("/analytics", response_model=AnalyticsReport)
def get_analytics(service: Service) -> AnalyticsReport:
    with translated():
        return service.analytics()
