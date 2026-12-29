from typing import Annotated

from fastapi import APIRouter, Body, Depends, Header, Path, Query, Request, status
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, ValidationError

from app.api.auth_gate import authenticate, pick_role
from app.api.dependencies import DatabaseSession
from app.api.errors import ApiError, safe_detail
from app.auth.modes import effective_auth_mode
from app.infrastructure.persistence.tste_decisions import (
    SqlAlchemyTsteAuditStore,
    SqlAlchemyTsteDecisionStore,
)
from app.infrastructure.persistence.tste_identity import SqlAlchemyTsteIdentityLinkStore
from app.infrastructure.persistence.tste_person import SqlAlchemyTstePersonStore
from app.infrastructure.persistence.tste_review_cycles import SqlAlchemyTsteReviewCycleStore
from app.infrastructure.persistence.tste_runs import SqlAlchemyTsteRunStore
from app.settings import ApiSettings
from app.tste.application.access import AccessDeniedError, AccessGate
from app.tste.application.capability_service import UnknownScenarioError
from app.tste.application.capacity_service import CapacityPlanService
from app.tste.application.decision_service import (
    DecisionBlockedError,
    DecisionService,
    InvalidDecisionError,
    UnknownDecisionError,
)
from app.tste.application.kpi_service import KpiService
from app.tste.application.personal_service import (
    PersonalService,
    RetryKeyReusedError,
    SlotsNotEnabledError,
    UnknownOfferError,
    UnknownPersonError,
    UnknownRequestError,
)
from app.tste.application.personal_views import (
    IncomingRequest,
    MyActivity,
    MyDecision,
    MyProfile,
    RunSupportRequest,
)
from app.tste.application.project_service import ProjectService, UnknownRoleError
from app.tste.application.review_cycle_service import ReviewCycleService
from app.tste.application.scenario_service import (
    EXPORT_FORMATS,
    ScenarioService,
    UnknownDatasetError,
    UnknownExportFormatError,
    UnknownRunError,
)
from app.tste.application.views import (
    DatasetSummary,
    ProjectOverview,
    RecomputeRequest,
    RecomputeResult,
    RunRequest,
    StoredRun,
    TeamEditRequest,
)
from app.tste.domain.base import TsteModel
from app.tste.domain.capacity_plan import CapacityPlan
from app.tste.domain.decision import ConfirmationRequest, DecisionRequest, DecisionView
from app.tste.domain.edit import TeamEditResult
from app.tste.domain.governance import Action, Actor, AuditEvent, TsteRole
from app.tste.domain.kpi import KpiOverview
from app.tste.domain.models import Identifier
from app.tste.domain.personal import (
    AnswerInput,
    OfferInput,
    PreferenceInput,
    RevokeInput,
    StaleWriteError,
    SupportRequestInput,
    WithdrawInput,
)
from app.tste.domain.role_cards import RoleCardInput

router = APIRouter(prefix="/tste", tags=["tste"])

# An ID in the path is at most 64 characters, as everything stored and audited is; a longer
# one is refused as invalid (422) instead of failing the audit record (NFR-SEC-18).
PathId = Annotated[str, Path(min_length=1, max_length=64)]


def get_service(request: Request, session: DatabaseSession) -> ScenarioService:
    settings: ApiSettings = request.app.state.settings
    return ScenarioService(
        SqlAlchemyTsteRunStore(session),
        inputs=SqlAlchemyTstePersonStore(session),
        realign_enabled=settings.tste_v3_scenarios,
    )


def get_project_service(
    session: DatabaseSession, service: Annotated[ScenarioService, Depends(get_service)]
) -> ProjectService:
    return ProjectService(service, SqlAlchemyTstePersonStore(session))


def get_review_cycle_service(
    session: DatabaseSession, service: Annotated[ScenarioService, Depends(get_service)]
) -> ReviewCycleService:
    return ReviewCycleService(
        service, SqlAlchemyTsteReviewCycleStore(session), SqlAlchemyTstePersonStore(session)
    )


def get_personal_service(
    request: Request,
    session: DatabaseSession,
    service: Annotated[ScenarioService, Depends(get_service)],
) -> PersonalService:
    settings: ApiSettings = request.app.state.settings
    return PersonalService(
        service,
        SqlAlchemyTstePersonStore(session),
        SqlAlchemyTsteDecisionStore(session),
        # Time slots on requests exist only with review cycles switched on (ADR-024 Q-1).
        cycles=(
            get_review_cycle_service(session, service) if settings.tste_review_cycles else None
        ),
    )


def get_decision_service(
    session: DatabaseSession, service: Annotated[ScenarioService, Depends(get_service)]
) -> DecisionService:
    return DecisionService(service, SqlAlchemyTsteDecisionStore(session))


def get_kpi_service(session: DatabaseSession) -> KpiService:
    return KpiService(
        SqlAlchemyTsteRunStore(session),
        SqlAlchemyTsteDecisionStore(session),
        SqlAlchemyTstePersonStore(session),
    )


def get_gate(
    request: Request,
    session: DatabaseSession,
    role: Annotated[
        str | None,
        Header(
            alias="X-TSTE-Role",
            description="Demo role switch: pl, staffing, member, tno_hr or admin.",
            max_length=16,
        ),
    ] = None,
    actor_id: Annotated[
        str | None,
        Header(alias="X-TSTE-Actor", description="Optional pseudonymous actor id.", max_length=64),
    ] = None,
) -> AccessGate:
    """Who is calling: the verified identity (oidc), or a demo claim outside production."""
    settings: ApiSettings = request.app.state.settings
    mode = effective_auth_mode(settings, settings.tste_auth)
    if mode is None:
        # Nothing is configured in production, and a role claimed in a header proves nothing.
        raise ApiError(
            status.HTTP_401_UNAUTHORIZED,
            "TSTE_AUTH_NOT_CONFIGURED",
            "TSTE authentication is not configured for this environment.",
        )
    if mode == "oidc":
        identity = authenticate(request, prefix="TSTE")
        granted = pick_role(identity, dict(settings.tste_role_map), role, prefix="TSTE")
        try:
            verified_role = TsteRole(granted)
        except ValueError:
            raise ApiError(
                status.HTTP_403_FORBIDDEN, "TSTE_ROLE_NOT_GRANTED", "That role is not available."
            ) from None
        person = (
            SqlAlchemyTsteIdentityLinkStore(session).person_for(identity.subject)
            if verified_role is TsteRole.MEMBER
            else None
        )
        return AccessGate(
            SqlAlchemyTsteAuditStore(session),
            Actor(role=verified_role, actor_id=identity.subject),
            person_id=person,
            person_linked_only=True,
        )
    if role is None:
        role = TsteRole.PL.value
    try:
        actor = Actor(role=TsteRole(role), actor_id=actor_id or None)
    except (ValueError, ValidationError):
        raise ApiError(
            status.HTTP_400_BAD_REQUEST, "TSTE_ROLE_INVALID", "The TSTE role or actor is invalid."
        ) from None
    return AccessGate(SqlAlchemyTsteAuditStore(session), actor)


Service = Annotated[ScenarioService, Depends(get_service)]
Decisions = Annotated[DecisionService, Depends(get_decision_service)]
Personal = Annotated[PersonalService, Depends(get_personal_service)]
Kpis = Annotated[KpiService, Depends(get_kpi_service)]
Projects = Annotated[ProjectService, Depends(get_project_service)]
Gate = Annotated[AccessGate, Depends(get_gate)]


class DatasetListResponse(BaseModel):
    datasets: list[DatasetSummary]


class DecisionListResponse(BaseModel):
    decisions: list[DecisionView]


class AuditListResponse(BaseModel):
    events: list[AuditEvent]


def allow(
    gate: AccessGate,
    action: Action,
    *,
    run_id: str | None = None,
    target_id: str | None = None,
    detail: str | None = None,
) -> None:
    try:
        gate.require(action, run_id=run_id, target_id=target_id, detail=detail)
    except AccessDeniedError:
        raise ApiError(
            status.HTTP_403_FORBIDDEN,
            "TSTE_FORBIDDEN",
            "This role is not allowed to perform this action.",
        ) from None


def _invalid_request(error: Exception) -> ApiError:
    return ApiError(
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "TSTE_INVALID_REQUEST",
        safe_detail(error),
    )


def _run_not_found() -> ApiError:
    return ApiError(
        status.HTTP_404_NOT_FOUND, "TSTE_RUN_NOT_FOUND", "The scenario run was not found."
    )


def _decision_not_found() -> ApiError:
    return ApiError(
        status.HTTP_404_NOT_FOUND, "TSTE_DECISION_NOT_FOUND", "The decision was not found."
    )


def _dataset_not_found() -> ApiError:
    return ApiError(
        status.HTTP_404_NOT_FOUND, "TSTE_DATASET_NOT_FOUND", "The dataset was not found."
    )


@router.get("/datasets", response_model=DatasetListResponse)
def list_datasets(service: Service, gate: Gate) -> DatasetListResponse:
    allow(gate, Action.VIEW_DATASETS)
    return DatasetListResponse(datasets=list(service.list_datasets()))


@router.get("/datasets/{dataset_id}/overview", response_model=ProjectOverview)
def dataset_overview(dataset_id: PathId, service: Service, gate: Gate) -> ProjectOverview:
    allow(gate, Action.VIEW_PROJECT, target_id=dataset_id)
    try:
        return service.overview(dataset_id)
    except UnknownDatasetError:
        raise _dataset_not_found() from None


@router.get("/datasets/{dataset_id}/kpi", response_model=KpiOverview)
def dataset_kpi(dataset_id: PathId, kpis: Kpis, gate: Gate) -> KpiOverview:
    allow(gate, Action.VIEW_KPI, target_id=dataset_id)
    try:
        return kpis.overview(dataset_id)
    except UnknownDatasetError:
        raise _dataset_not_found() from None


@router.put("/datasets/{dataset_id}/roles/{role_id}", response_model=ProjectOverview)
def edit_role_card(
    dataset_id: PathId, role_id: PathId, request: RoleCardInput, projects: Projects, gate: Gate
) -> ProjectOverview:
    allow(gate, Action.EDIT_ROLE_CARD, target_id=role_id[:64], detail="edit_role")
    try:
        return projects.edit_role(dataset_id, role_id, request)
    except UnknownDatasetError:
        raise _dataset_not_found() from None
    except UnknownRoleError:
        raise ApiError(
            status.HTTP_404_NOT_FOUND, "TSTE_ROLE_NOT_FOUND", "The role was not found."
        ) from None
    except ValueError as error:
        raise _invalid_request(error) from None


@router.get("/datasets/{dataset_id}/export", response_class=PlainTextResponse)
def export_dataset(
    dataset_id: PathId,
    service: Service,
    gate: Gate,
    export_format: Annotated[
        str, Query(alias="format", pattern="^(json|roles_csv|evidence_csv)$")
    ] = "json",
) -> PlainTextResponse:
    allow(gate, Action.EXPORT_DATA, target_id=dataset_id, detail=f"format:{export_format}")
    try:
        filename, text = service.export(dataset_id, export_format)
    except UnknownDatasetError:
        raise _dataset_not_found() from None
    except UnknownExportFormatError:
        raise ApiError(
            status.HTTP_400_BAD_REQUEST,
            "TSTE_EXPORT_FORMAT_INVALID",
            f"format must be one of {', '.join(EXPORT_FORMATS)}.",
        ) from None
    media = "text/csv" if export_format.endswith("csv") else "application/json"
    return PlainTextResponse(
        text,
        media_type=f"{media}; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post(
    "/datasets/{dataset_id}/scenarios",
    response_model=StoredRun,
    status_code=status.HTTP_201_CREATED,
)
def run_scenarios(
    dataset_id: PathId,
    service: Service,
    gate: Gate,
    request: Annotated[RunRequest | None, Body()] = None,
) -> StoredRun:
    allow(gate, Action.RUN_SCENARIOS, target_id=dataset_id, detail="generate")
    try:
        return service.run(dataset_id, request)
    except UnknownDatasetError:
        raise _dataset_not_found() from None
    except ValueError as error:
        raise _invalid_request(error) from None


@router.get("/scenarios/{run_id}", response_model=StoredRun)
def get_scenario_run(run_id: PathId, service: Service, gate: Gate) -> StoredRun:
    allow(gate, Action.VIEW_RUN, run_id=run_id)
    try:
        return service.get_run(run_id)
    except UnknownRunError:
        raise _run_not_found() from None


@router.post(
    "/scenarios/{run_id}/recompute",
    response_model=RecomputeResult,
    status_code=status.HTTP_201_CREATED,
)
def recompute_scenarios(
    run_id: PathId,
    request: RecomputeRequest,
    service: Service,
    gate: Gate,
) -> RecomputeResult:
    allow(gate, Action.RUN_SCENARIOS, run_id=run_id, detail="recompute")
    try:
        return service.recompute(run_id, request)
    except UnknownRunError:
        raise _run_not_found() from None
    except UnknownDatasetError:
        raise _dataset_not_found() from None
    except ValueError as error:
        raise _invalid_request(error) from None


@router.post("/scenarios/{run_id}/evaluate-team", response_model=TeamEditResult)
def evaluate_team(
    run_id: PathId, request: TeamEditRequest, service: Service, gate: Gate
) -> TeamEditResult:
    allow(gate, Action.RUN_SCENARIOS, run_id=run_id, detail="evaluate_team")
    try:
        return service.evaluate_team(run_id, request.assignments)
    except UnknownRunError:
        raise _run_not_found() from None
    except ValueError as error:
        raise _invalid_request(error) from None


@router.get("/scenarios/{run_id}/capacity", response_model=CapacityPlan)
def scenario_capacity(
    run_id: PathId,
    service: Service,
    gate: Gate,
    scenario_id: Annotated[str, Query(alias="scenarioId", min_length=1, max_length=64)],
) -> CapacityPlan:
    """UI-29: weekly demand against permitted hours, as totals and per role. Nothing per person."""
    # Authorise before looking anything up, so a refusal says nothing about whether the run exists.
    allow(gate, Action.VIEW_RUN, run_id=run_id, detail="capacity_plan")
    try:
        return CapacityPlanService(service).plan(run_id, scenario_id)
    except UnknownRunError:
        raise _run_not_found() from None
    except UnknownScenarioError:
        raise ApiError(
            status.HTTP_404_NOT_FOUND,
            "TSTE_SCENARIO_NOT_FOUND",
            "The scenario was not found in this run.",
        ) from None


@router.get("/scenarios/{run_id}/decisions", response_model=DecisionListResponse)
def list_decisions(run_id: PathId, decisions: Decisions, gate: Gate) -> DecisionListResponse:
    allow(gate, Action.VIEW_DECISIONS, run_id=run_id)
    try:
        return DecisionListResponse(decisions=list(decisions.list(run_id)))
    except UnknownRunError:
        raise _run_not_found() from None


@router.post(
    "/scenarios/{run_id}/decisions",
    response_model=DecisionView,
    status_code=status.HTTP_201_CREATED,
)
def record_decision(
    run_id: PathId, request: DecisionRequest, decisions: Decisions, gate: Gate
) -> DecisionView:
    allow(gate, Action.RECORD_DECISION, run_id=run_id, detail=f"kind:{request.kind.value}")
    try:
        view = decisions.record(run_id, gate.actor, request)
    except UnknownRunError:
        raise _run_not_found() from None
    except DecisionBlockedError as error:
        raise ApiError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "TSTE_DECISION_BLOCKED",
            f"This team breaks required conditions and cannot be recommended: {error}"[:300],
        ) from None
    except ValueError as error:
        raise _invalid_request(error) from None
    gate.note(
        Action.RECORD_DECISION,
        run_id=run_id,
        target_id=view.decision.decision_id,
        detail="override" if view.decision.override else "recorded",
    )
    return view


@router.post("/decisions/{decision_id}/confirmations", response_model=DecisionView)
def confirm_decision(
    decision_id: PathId, request: ConfirmationRequest, decisions: Decisions, gate: Gate
) -> DecisionView:
    allow(
        gate,
        Action.CONFIRM_DECISION,
        target_id=decision_id,
        detail=f"{request.response.value}:{request.slot}"[:80],
    )
    try:
        return decisions.confirm(decision_id, gate.actor, request)
    except UnknownDecisionError:
        raise _decision_not_found() from None
    except InvalidDecisionError as error:
        raise _invalid_request(error) from None


@router.get("/audit", response_model=AuditListResponse)
def list_audit_events(
    gate: Gate, limit: Annotated[int, Query(ge=1, le=200)] = 100
) -> AuditListResponse:
    allow(gate, Action.VIEW_AUDIT)
    return AuditListResponse(events=list(gate.recent(limit)))


# ---- the person's own screens (TSTE-007) ------------------------------------------------------

DatasetQuery = Annotated[str, Query(alias="datasetId", min_length=1, max_length=64)]


class DatasetRef(TsteModel):
    dataset_id: Identifier


class PreferenceRequest(PreferenceInput):
    dataset_id: Identifier


class OfferRequest(OfferInput):
    dataset_id: Identifier


class IncomingListResponse(BaseModel):
    requests: list[IncomingRequest]


class MyDecisionsResponse(BaseModel):
    decisions: list[MyDecision]


class RunRequestsResponse(BaseModel):
    requests: list[RunSupportRequest]


def me(gate: AccessGate) -> str:
    """The signed-in person is the actor id. A member can only ever act as themselves."""
    if gate.person_linked_only:
        # Verified identity: only the person this login is linked to, never one it names.
        if gate.person_id is None:
            raise ApiError(
                status.HTTP_403_FORBIDDEN,
                "TSTE_PERSON_NOT_LINKED",
                "This login is not linked to a person in the dataset.",
            )
        return gate.person_id
    if gate.actor.actor_id is None:
        raise ApiError(
            status.HTTP_400_BAD_REQUEST,
            "TSTE_ACTOR_REQUIRED",
            "Set your pseudonymous person ID as the actor to use this screen.",
        )
    return gate.actor.actor_id


def own_data_errors(error: Exception) -> ApiError:
    if isinstance(error, UnknownDatasetError):
        return _dataset_not_found()
    if isinstance(error, UnknownPersonError):
        return ApiError(
            status.HTTP_404_NOT_FOUND,
            "TSTE_PERSON_NOT_FOUND",
            "The actor is not a person in this dataset.",
        )
    if isinstance(error, UnknownOfferError):
        return ApiError(
            status.HTTP_404_NOT_FOUND, "TSTE_OFFER_NOT_FOUND", "The support offer was not found."
        )
    if isinstance(error, UnknownRequestError):
        return ApiError(
            status.HTTP_404_NOT_FOUND, "TSTE_REQUEST_NOT_FOUND", "The request was not found."
        )
    if isinstance(error, UnknownRunError):
        return _run_not_found()
    if isinstance(error, StaleWriteError):
        return stale_write()
    if isinstance(error, RetryKeyReusedError):
        return ApiError(
            status.HTTP_409_CONFLICT,
            "TSTE_RETRY_KEY_REUSED",
            "That retry key was already used for a different request.",
        )
    if isinstance(error, SlotsNotEnabledError):
        return ApiError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "TSTE_REVIEW_CYCLES_OFF",
            "Time slots for review cycles are not enabled.",
        )
    return _invalid_request(error)


def stale_write() -> ApiError:
    return ApiError(
        status.HTTP_409_CONFLICT,
        "TSTE_STALE_REVISION",
        "The record changed since it was read. Read it again and retry.",
    )


OWN_ERRORS = (
    UnknownDatasetError,
    UnknownPersonError,
    UnknownOfferError,
    UnknownRequestError,
    UnknownRunError,
    StaleWriteError,
    RetryKeyReusedError,
    SlotsNotEnabledError,
    ValueError,
)

RetryKey = Annotated[
    str | None,
    Header(
        alias="Idempotency-Key",
        description="Optional retry key. The same key and body return the first result.",
        min_length=8,
        max_length=80,
    ),
]


@router.get("/me/profile", response_model=MyProfile)
def my_profile(dataset_id: DatasetQuery, personal: Personal, gate: Gate) -> MyProfile:
    allow(gate, Action.MANAGE_OWN_INPUTS, target_id=dataset_id, detail="view_profile")
    try:
        return personal.profile(dataset_id, me(gate))
    except OWN_ERRORS as error:
        raise own_data_errors(error) from None


@router.put("/me/preferences", response_model=MyProfile)
def save_my_preference(request: PreferenceRequest, personal: Personal, gate: Gate) -> MyProfile:
    allow(gate, Action.MANAGE_OWN_INPUTS, target_id=request.dataset_id, detail="save_preference")
    try:
        return personal.save_preference(
            request.dataset_id,
            me(gate),
            PreferenceInput.model_validate(request.model_dump(exclude={"dataset_id"})),
        )
    except OWN_ERRORS as error:
        raise own_data_errors(error) from None


@router.post("/me/preferences/revoke", response_model=MyProfile)
def revoke_my_preference(request: DatasetRef, personal: Personal, gate: Gate) -> MyProfile:
    allow(gate, Action.MANAGE_OWN_INPUTS, target_id=request.dataset_id, detail="revoke_preference")
    try:
        return personal.revoke_preference(request.dataset_id, me(gate))
    except OWN_ERRORS as error:
        raise own_data_errors(error) from None


@router.post("/me/support-offers", response_model=MyProfile, status_code=status.HTTP_201_CREATED)
def create_my_offer(request: OfferRequest, personal: Personal, gate: Gate) -> MyProfile:
    allow(gate, Action.MANAGE_OWN_INPUTS, target_id=request.dataset_id, detail="create_offer")
    try:
        return personal.create_offer(
            request.dataset_id,
            me(gate),
            OfferInput.model_validate(request.model_dump(exclude={"dataset_id"})),
        )
    except OWN_ERRORS as error:
        raise own_data_errors(error) from None


@router.put("/me/support-offers/{offer_id}", response_model=MyProfile)
def update_my_offer(
    offer_id: PathId, request: OfferRequest, personal: Personal, gate: Gate
) -> MyProfile:
    allow(gate, Action.MANAGE_OWN_INPUTS, target_id=offer_id[:64], detail="update_offer")
    try:
        return personal.update_offer(
            request.dataset_id,
            me(gate),
            offer_id,
            OfferInput.model_validate(request.model_dump(exclude={"dataset_id"})),
        )
    except OWN_ERRORS as error:
        raise own_data_errors(error) from None


@router.post("/me/support-offers/{offer_id}/revoke", response_model=MyProfile)
def revoke_my_offer(
    offer_id: PathId, request: DatasetRef, personal: Personal, gate: Gate
) -> MyProfile:
    allow(gate, Action.MANAGE_OWN_INPUTS, target_id=offer_id[:64], detail="revoke_offer")
    try:
        return personal.revoke_offer(request.dataset_id, me(gate), offer_id)
    except OWN_ERRORS as error:
        raise own_data_errors(error) from None


@router.get("/me/support-requests", response_model=IncomingListResponse)
def my_support_requests(
    dataset_id: DatasetQuery, personal: Personal, gate: Gate
) -> IncomingListResponse:
    allow(gate, Action.MANAGE_OWN_INPUTS, target_id=dataset_id, detail="view_requests")
    try:
        return IncomingListResponse(requests=list(personal.incoming_requests(dataset_id, me(gate))))
    except OWN_ERRORS as error:
        raise own_data_errors(error) from None


@router.post("/me/support-requests/{request_id}/answer", response_model=IncomingRequest)
def answer_support_request(
    request_id: PathId,
    request: AnswerInput,
    personal: Personal,
    gate: Gate,
    retry_key: RetryKey = None,
) -> IncomingRequest:
    allow(
        gate,
        Action.ANSWER_SUPPORT,
        target_id=request_id[:64],
        detail=f"answer:{request.response.value}",
    )
    try:
        return personal.answer_request(request_id, me(gate), request, retry_key=retry_key)
    except OWN_ERRORS as error:
        raise own_data_errors(error) from None


@router.post("/me/support-requests/{request_id}/revoke", response_model=IncomingRequest)
def revoke_support_request(
    request_id: PathId,
    personal: Personal,
    gate: Gate,
    request: Annotated[RevokeInput | None, Body()] = None,
    retry_key: RetryKey = None,
) -> IncomingRequest:
    """The person takes back their own acceptance (ADR-024 Q-5). Only the person asked can do
    this; to anyone else the request does not exist. The answer names no affected plan."""
    allow(gate, Action.ANSWER_SUPPORT, target_id=request_id[:64], detail="revoke_acceptance")
    try:
        return personal.revoke_request(
            request_id,
            me(gate),
            request.expected_revision if request else None,
            retry_key=retry_key,
        )
    except OWN_ERRORS as error:
        raise own_data_errors(error) from None


@router.get("/me/decisions", response_model=MyDecisionsResponse)
def my_decisions(dataset_id: DatasetQuery, personal: Personal, gate: Gate) -> MyDecisionsResponse:
    allow(gate, Action.MANAGE_OWN_INPUTS, target_id=dataset_id, detail="view_my_decisions")
    try:
        return MyDecisionsResponse(decisions=list(personal.my_decisions(dataset_id, me(gate))))
    except OWN_ERRORS as error:
        raise own_data_errors(error) from None


@router.get("/me/activity", response_model=MyActivity)
def my_activity(gate: Gate, limit: Annotated[int, Query(ge=1, le=100)] = 50) -> MyActivity:
    allow(gate, Action.MANAGE_OWN_INPUTS, detail="view_activity")
    me(gate)
    return MyActivity(events=gate.own_events(limit))


@router.get("/scenarios/{run_id}/support-requests", response_model=RunRequestsResponse)
def run_support_requests(run_id: PathId, personal: Personal, gate: Gate) -> RunRequestsResponse:
    allow(gate, Action.VIEW_SUPPORT_REQUESTS, run_id=run_id)
    try:
        return RunRequestsResponse(requests=list(personal.run_requests(run_id, gate.actor)))
    except OWN_ERRORS as error:
        raise own_data_errors(error) from None


@router.post(
    "/scenarios/{run_id}/support-requests",
    response_model=RunSupportRequest,
    status_code=status.HTTP_201_CREATED,
)
def send_support_request(
    run_id: PathId,
    request: SupportRequestInput,
    personal: Personal,
    gate: Gate,
    retry_key: RetryKey = None,
) -> RunSupportRequest:
    allow(gate, Action.REQUEST_SUPPORT, run_id=run_id, detail="send_request")
    try:
        return personal.request_support(run_id, gate.actor, request, retry_key=retry_key)
    except OWN_ERRORS as error:
        raise own_data_errors(error) from None


@router.post(
    "/scenarios/{run_id}/support-requests/{request_id}/withdraw",
    response_model=RunSupportRequest,
)
def withdraw_support_request(
    run_id: PathId,
    request_id: PathId,
    personal: Personal,
    gate: Gate,
    request: Annotated[WithdrawInput | None, Body()] = None,
    retry_key: RetryKey = None,
) -> RunSupportRequest:
    """Only the person who sent the request may take it back; to anyone else it does not exist."""
    allow(
        gate,
        Action.REQUEST_SUPPORT,
        run_id=run_id,
        target_id=request_id[:64],
        detail="withdraw_request",
    )
    try:
        return personal.withdraw_request(
            run_id,
            request_id,
            gate.actor,
            request.expected_revision if request else None,
            retry_key=retry_key,
        )
    except OWN_ERRORS as error:
        raise own_data_errors(error) from None
