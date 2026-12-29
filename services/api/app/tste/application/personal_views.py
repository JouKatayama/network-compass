"""Read models for the person-facing screens. Each shows only that person's own information."""

from datetime import date, datetime

from app.tste.domain.base import TsteModel
from app.tste.domain.decision import DecisionKind, DecisionStatus, SlotState
from app.tste.domain.enums import AcceptanceStatus
from app.tste.domain.governance import AuditEvent, TsteRole
from app.tste.domain.models import SharedPreference, SupportOffer
from app.tste.domain.personal import RequestState, SupportPurpose, SupportSlot


class MyOffer(TsteModel):
    offer: SupportOffer
    in_effect: bool
    committed_hours: float


class MyProfile(TsteModel):
    dataset_id: str
    person_id: str
    pseudonym: str
    as_of: date
    preference: SharedPreference | None
    preference_in_effect: bool
    offers: tuple[MyOffer, ...]
    skill_options: tuple[str, ...]


class IncomingRequest(TsteModel):
    request_id: str
    offer_id: str
    role_id: str
    role_title: str
    project_name: str
    hours_per_week: float
    acceptance_status: AcceptanceStatus
    requested_by_role: TsteRole
    created_at: datetime
    answered_at: datetime | None
    purpose: SupportPurpose | None = None
    needed_by: date | None = None
    withdrawn_at: datetime | None = None
    # ADR-024: where it stands now, the slot it asks for, and the revision to send back.
    state: RequestState = RequestState.PENDING
    revision: int = 1
    revoked_at: datetime | None = None
    slot: SupportSlot | None = None
    slot_confirmed_at: datetime | None = None
    answer_by: datetime | None = None
    valid_until: datetime | None = None


class RunSupportRequest(TsteModel):
    """What a PL or Staffing user sees about a request they sent (names only as pseudonyms)."""

    request_id: str
    offer_id: str
    expert_pseudonym: str
    role_id: str
    role_title: str
    hours_per_week: float
    acceptance_status: AcceptanceStatus
    created_at: datetime
    answered_at: datetime | None
    purpose: SupportPurpose | None = None
    needed_by: date | None = None
    withdrawn_at: datetime | None = None
    # ADR-024: where it stands now, the slot it asks for, and the revision to send back.
    state: RequestState = RequestState.PENDING
    revision: int = 1
    revoked_at: datetime | None = None
    slot: SupportSlot | None = None
    slot_confirmed_at: datetime | None = None
    answer_by: datetime | None = None
    valid_until: datetime | None = None
    # Whether the caller is the one who sent it, by the same rule as taking it back. The screen
    # offers to take back only what the caller sent; the server still checks every time.
    sent_by_you: bool = False


class MyRole(TsteModel):
    role_id: str
    role_title: str
    is_stretch: bool


class MyDecision(TsteModel):
    """A recommendation that involves me. Nothing about anyone else, and no rationale."""

    decision_id: str
    created_at: datetime
    kind: DecisionKind
    status: DecisionStatus
    my_slot: str
    my_state: SlotState
    my_roles: tuple[MyRole, ...]
    has_open_conditions: bool
    decided_by_role: TsteRole


class MyActivity(TsteModel):
    events: tuple[AuditEvent, ...]
