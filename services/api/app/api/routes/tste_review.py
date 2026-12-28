"""Review cycles (ADR-024). Registered only when NETWORK_COMPASS_TSTE_REVIEW_CYCLES is on."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status

from app.api.errors import ApiError
from app.api.routes.tste import (
    Gate,
    _dataset_not_found,
    _invalid_request,
    allow,
    get_review_cycle_service,
    stale_write,
)
from app.tste.application.review_cycle_service import ReviewCycleService, UnknownCycleError
from app.tste.application.scenario_service import UnknownDatasetError
from app.tste.domain.governance import Action
from app.tste.domain.personal import StaleWriteError
from app.tste.domain.review_cycle import ReviewCycleInput, ReviewCycleView

router = APIRouter(prefix="/tste", tags=["tste-review-cycles"])

Cycles = Annotated[ReviewCycleService, Depends(get_review_cycle_service)]
DatasetId = Annotated[str, Path(min_length=1, max_length=64)]
CycleId = Annotated[str, Path(min_length=1, max_length=64)]


def _cycle_not_found() -> ApiError:
    # The same answer whether the cycle is missing or belongs elsewhere: nothing is revealed.
    return ApiError(
        status.HTTP_404_NOT_FOUND, "TSTE_REVIEW_CYCLE_NOT_FOUND", "The review cycle was not found."
    )


@router.get("/datasets/{dataset_id}/review-cycles/{cycle_id}", response_model=ReviewCycleView)
def get_review_cycle(
    dataset_id: DatasetId,
    cycle_id: CycleId,
    cycles: Cycles,
    gate: Gate,
    revision: Annotated[int | None, Query(ge=1)] = None,
) -> ReviewCycleView:
    allow(gate, Action.VIEW_REVIEW_CYCLE, target_id=cycle_id, detail="view_review_cycle")
    try:
        return cycles.get(dataset_id, cycle_id, revision)
    except UnknownDatasetError:
        raise _dataset_not_found() from None
    except UnknownCycleError:
        raise _cycle_not_found() from None


@router.post(
    "/datasets/{dataset_id}/review-cycles",
    response_model=ReviewCycleView,
    status_code=status.HTTP_201_CREATED,
)
def create_review_cycle(
    dataset_id: DatasetId, request: ReviewCycleInput, cycles: Cycles, gate: Gate
) -> ReviewCycleView:
    """A new version of the cycle's fixed scope. Earlier versions are never changed, and an
    original due date never moves (a new date goes in revisedDue)."""
    allow(
        gate,
        Action.MANAGE_REVIEW_CYCLE,
        target_id=request.cycle_id,
        detail=f"review_cycle:{request.adjustment.value}",
    )
    try:
        return cycles.create(dataset_id, gate.actor, request)
    except UnknownDatasetError:
        raise _dataset_not_found() from None
    except StaleWriteError:
        raise stale_write() from None
    except ValueError as error:
        raise _invalid_request(error) from None
