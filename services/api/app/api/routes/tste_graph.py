"""Capability Graph route (ADR-015). Registered only when the feature flag is on."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status

from app.api.errors import ApiError
from app.api.routes.tste import Gate, Service, _run_not_found, allow
from app.tste.application.capability_service import (
    CapabilityGraphService,
    DatasetMismatchError,
    UnknownScenarioError,
)
from app.tste.application.scenario_service import UnknownRunError
from app.tste.domain.capability_diff import ProjectionDiff
from app.tste.domain.capability_graph import GraphProjection
from app.tste.domain.capability_plan import ComplementPlan
from app.tste.domain.governance import Action

router = APIRouter(prefix="/tste", tags=["tste-capability-graph"])

# An ID in the path is at most 64 characters, as everything stored and audited is; a longer
# one is refused as invalid (422) instead of failing the audit record (NFR-SEC-18).
PathId = Annotated[str, Path(min_length=1, max_length=64)]


def get_graph_service(service: Service) -> CapabilityGraphService:
    return CapabilityGraphService(service)


GraphService = Annotated[CapabilityGraphService, Depends(get_graph_service)]
ScenarioQuery = Annotated[str, Query(alias="scenarioId", min_length=1, max_length=64)]


@router.get("/capability-graph/diff", response_model=ProjectionDiff)
def capability_graph_diff(
    from_run_id: Annotated[str, Query(alias="fromRunId", min_length=1, max_length=64)],
    from_scenario_id: Annotated[str, Query(alias="fromScenarioId", min_length=1, max_length=64)],
    to_run_id: Annotated[str, Query(alias="toRunId", min_length=1, max_length=64)],
    to_scenario_id: Annotated[str, Query(alias="toScenarioId", min_length=1, max_length=64)],
    graphs: GraphService,
    gate: Gate,
) -> ProjectionDiff:
    # Both runs are authorised before either is looked up.
    allow(gate, Action.VIEW_RUN, run_id=from_run_id, detail="capability_graph_diff")
    if to_run_id != from_run_id:
        allow(gate, Action.VIEW_RUN, run_id=to_run_id, detail="capability_graph_diff")
    try:
        return graphs.diff(from_run_id, from_scenario_id, to_run_id, to_scenario_id)
    except UnknownRunError:
        raise _run_not_found() from None
    except UnknownScenarioError:
        raise ApiError(
            status.HTTP_404_NOT_FOUND,
            "TSTE_SCENARIO_NOT_FOUND",
            "The scenario was not found in this run.",
        ) from None
    except DatasetMismatchError:
        raise ApiError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "TSTE_GRAPH_DIFF_MISMATCH",
            "The two runs belong to different datasets.",
        ) from None


@router.get("/scenarios/{run_id}/capability-graph/complements", response_model=ComplementPlan)
def capability_complements(
    run_id: PathId, scenario_id: ScenarioQuery, graphs: GraphService, gate: Gate
) -> ComplementPlan:
    # Authorise before looking anything up, so a refusal says nothing about whether the run exists.
    allow(gate, Action.VIEW_RUN, run_id=run_id, detail="capability_complements")
    try:
        return graphs.complements(run_id, scenario_id)
    except UnknownRunError:
        raise _run_not_found() from None
    except UnknownScenarioError:
        raise ApiError(
            status.HTTP_404_NOT_FOUND,
            "TSTE_SCENARIO_NOT_FOUND",
            "The scenario was not found in this run.",
        ) from None


@router.get("/scenarios/{run_id}/capability-graph", response_model=GraphProjection)
def capability_graph(
    run_id: PathId, scenario_id: ScenarioQuery, graphs: GraphService, gate: Gate
) -> GraphProjection:
    # Authorise before looking anything up, so a refusal says nothing about whether the run exists.
    allow(gate, Action.VIEW_RUN, run_id=run_id, detail="capability_graph")
    try:
        return graphs.projection(run_id, scenario_id)
    except UnknownRunError:
        raise _run_not_found() from None
    except UnknownScenarioError:
        raise ApiError(
            status.HTTP_404_NOT_FOUND,
            "TSTE_SCENARIO_NOT_FOUND",
            "The scenario was not found in this run.",
        ) from None
