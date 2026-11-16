"""Human decisions on AI proposals (FR-050/051/052, HC-T5).

An "agreement" here is a record that the required people agreed. It never places anyone:
the real assignment still goes through the existing staffing process.
"""

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Self

from pydantic import Field, StringConstraints, model_validator

from app.tste.domain.base import TsteModel
from app.tste.domain.diff import AssignmentChange
from app.tste.domain.evaluation import Feasibility
from app.tste.domain.governance import ActorId, TsteRole
from app.tste.domain.models import Identifier
from app.tste.domain.proposal import Assignment

Rationale = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
Slot = Annotated[str, StringConstraints(pattern=r"^(pl|staffing|member:[A-Za-z0-9_\-]{1,64})$")]

PL_SLOT = "pl"
STAFFING_SLOT = "staffing"
MEMBER_PREFIX = "member:"


class DecisionKind(StrEnum):
    RECOMMEND = "recommend"
    HOLD = "hold"
    REJECT = "reject"
    REQUEST_CHANGE = "request_change"


class ConfirmationResponse(StrEnum):
    CONFIRM = "confirm"
    DECLINE = "decline"


class DecisionStatus(StrEnum):
    RECORDED = "recorded"
    AWAITING_CONFIRMATIONS = "awaiting_confirmations"
    AGREED_ON_RECORD = "agreed_on_record"
    DECLINED = "declined"


class SlotState(StrEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    DECLINED = "declined"


class OverrideRecord(TsteModel):
    """How the decided team differs from the AI proposal."""

    before: tuple[Assignment, ...]
    after: tuple[Assignment, ...]
    changes: tuple[AssignmentChange, ...]
    feasibility: Feasibility


class DecisionRecord(TsteModel):
    decision_id: Identifier
    run_id: Identifier
    scenario_id: Identifier | None
    kind: DecisionKind
    rationale: Rationale | None
    decided_by_role: TsteRole
    decided_by_id: ActorId | None
    created_at: datetime
    snapshot_hash: str
    final_assignments: tuple[Assignment, ...] = ()
    feasibility_at_decision: Feasibility | None = None
    open_conditions: tuple[str, ...] = ()
    required_slots: tuple[Slot, ...] = ()
    override: OverrideRecord | None = None


class ConfirmationRecord(TsteModel):
    confirmation_id: Identifier
    decision_id: Identifier
    slot: Slot
    response: ConfirmationResponse
    by_role: TsteRole
    by_id: ActorId | None
    created_at: datetime


class SlotStatus(TsteModel):
    slot: Slot
    state: SlotState
    responded_by_role: TsteRole | None = None
    responded_at: datetime | None = None


class DecisionView(TsteModel):
    decision: DecisionRecord
    status: DecisionStatus
    slots: tuple[SlotStatus, ...]
    has_open_conditions: bool
    no_external_write: bool = True


class DecisionRequest(TsteModel):
    kind: DecisionKind
    scenario_id: Identifier | None = None
    rationale: Rationale | None = None
    assignments: tuple[Assignment, ...] | None = Field(default=None, max_length=40)

    @model_validator(mode="after")
    def _shape(self) -> Self:
        if self.kind is DecisionKind.RECOMMEND:
            if self.scenario_id is None:
                raise ValueError("a recommendation must name the scenario")
        else:
            if self.rationale is None:
                raise ValueError("hold, reject and request_change need a rationale")
            if self.assignments is not None:
                raise ValueError("only a recommendation can carry a changed team")
        return self


class ConfirmationRequest(TsteModel):
    slot: Slot
    response: ConfirmationResponse = ConfirmationResponse.CONFIRM


def member_slot(person_id: str) -> str:
    return f"{MEMBER_PREFIX}{person_id}"


def required_slots_for(assignments: tuple[Assignment, ...]) -> tuple[str, ...]:
    people = sorted({a.person_id for a in assignments})
    return (PL_SLOT, STAFFING_SLOT, *(member_slot(p) for p in people))


def role_for_slot(slot: str) -> TsteRole:
    if slot == PL_SLOT:
        return TsteRole.PL
    if slot == STAFFING_SLOT:
        return TsteRole.STAFFING
    return TsteRole.MEMBER


def team_key(assignments: tuple[Assignment, ...]) -> tuple[tuple[str, str, bool], ...]:
    return tuple(sorted((a.role_id, a.person_id, a.is_stretch) for a in assignments))


def build_view(
    decision: DecisionRecord, confirmations: tuple[ConfirmationRecord, ...]
) -> DecisionView:
    """Latest response per slot wins; every response stays stored."""
    latest: dict[str, ConfirmationRecord] = {}
    for item in sorted(confirmations, key=lambda c: (c.created_at, c.confirmation_id)):
        latest[item.slot] = item
    slots = tuple(
        SlotStatus(
            slot=slot,
            state=(
                SlotState.PENDING
                if slot not in latest
                else SlotState.CONFIRMED
                if latest[slot].response is ConfirmationResponse.CONFIRM
                else SlotState.DECLINED
            ),
            responded_by_role=latest[slot].by_role if slot in latest else None,
            responded_at=latest[slot].created_at if slot in latest else None,
        )
        for slot in decision.required_slots
    )
    if decision.kind is not DecisionKind.RECOMMEND:
        status = DecisionStatus.RECORDED
    elif any(s.state is SlotState.DECLINED for s in slots):
        status = DecisionStatus.DECLINED
    elif all(s.state is SlotState.CONFIRMED for s in slots):
        status = DecisionStatus.AGREED_ON_RECORD
    else:
        status = DecisionStatus.AWAITING_CONFIRMATIONS
    return DecisionView(
        decision=decision,
        status=status,
        slots=slots,
        has_open_conditions=bool(decision.open_conditions),
    )
