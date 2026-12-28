"""What a person declares about themselves, and how it reaches the engine (HC-T3, HC-T6).

Person-declared data is layered over the base dataset. Nothing here infers anything: the
engine only ever sees what a person chose to disclose, for the purposes they chose.
"""

from datetime import UTC, date, datetime
from enum import StrEnum

from pydantic import AwareDatetime, Field, field_validator, model_validator

from app.tste.domain.base import TsteModel
from app.tste.domain.dataset import TsteDataset
from app.tste.domain.enums import (
    AcceptanceStatus,
    CollaborationNeed,
    Purpose,
    SupportType,
)
from app.tste.domain.governance import ActorId, TsteRole
from app.tste.domain.models import (
    Identifier,
    RoleRequirement,
    SharedPreference,
    SkillId,
    SupportOffer,
    SupportRequest,
    Text,
)
from app.tste.domain.role_cards import apply_role_cards

DISCLOSABLE_PURPOSES = (Purpose.SCENARIO_COMPARISON, Purpose.GROWTH_SUPPORT)


class PersonInputs(TsteModel):
    preferences: tuple[SharedPreference, ...] = ()
    offers: tuple[SupportOffer, ...] = ()
    requests: tuple[SupportRequest, ...] = ()
    # Role Cards edited by PL / Staffing. Kept here so a run's snapshot carries them too.
    roles: tuple[RoleRequirement, ...] = ()


def apply_person_inputs(dataset: TsteDataset, inputs: PersonInputs) -> TsteDataset:
    """Person-declared records replace base records with the same key; the rest are added."""
    people = {p.person_id for p in inputs.preferences}
    offer_ids = {o.offer_id for o in inputs.offers}
    request_ids = {r.request_id for r in inputs.requests}
    return TsteDataset(
        projects=dataset.projects,
        roles=apply_role_cards(dataset, inputs.roles).roles,
        tasks=dataset.tasks,
        persons=dataset.persons,
        evidence=dataset.evidence,
        capacity=dataset.capacity,
        preferences=(
            *(p for p in dataset.preferences if p.person_id not in people),
            *inputs.preferences,
        ),
        support_offers=(
            *(o for o in dataset.support_offers if o.offer_id not in offer_ids),
            *inputs.offers,
        ),
        support_requests=(
            *(r for r in dataset.support_requests if r.request_id not in request_ids),
            *inputs.requests,
        ),
        assets=dataset.assets,
    )


class PreferenceInput(TsteModel):
    """The form a person fills in. Disclosure is off unless they turn it on."""

    use_for_comparison: bool = False
    career_goals: tuple[Text, ...] = Field(default=(), max_length=5)
    stretch_skill_ids: tuple[SkillId, ...] = Field(default=(), max_length=10)
    collaboration_needs: tuple[CollaborationNeed, ...] = ()
    review_touchpoints_per_week: int | None = Field(default=None, ge=0, le=20)
    expires_at: date | None = None


def redact_for_snapshot(inputs: PersonInputs) -> PersonInputs:
    """What a stored run may carry about people, so a run never leaks what was not disclosed.

    The engine never reads free text, and it ignores anything that is withdrawn or was never
    disclosed. So a snapshot keeps only disclosed fields and drops career goals entirely;
    withdrawn or undisclosed entries keep nothing but the fact that they are unusable.
    """
    kept: list[SharedPreference] = []
    for p in inputs.preferences:
        if p.revoked or not p.disclosure_scope:
            kept.append(
                SharedPreference(
                    preference_id=p.preference_id,
                    person_id=p.person_id,
                    disclosure_scope=(),
                    revoked=p.revoked,
                )
            )
        else:
            kept.append(p.model_copy(update={"career_goals": ()}))
    return PersonInputs(
        preferences=tuple(kept),
        offers=inputs.offers,
        requests=inputs.requests,
        roles=inputs.roles,
    )


def build_preference(person_id: str, data: PreferenceInput) -> SharedPreference:
    return SharedPreference(
        preference_id=f"pref-{person_id}",
        person_id=person_id,
        disclosure_scope=(Purpose.SCENARIO_COMPARISON,) if data.use_for_comparison else (),
        career_goals=data.career_goals,
        stretch_skill_ids=data.stretch_skill_ids,
        collaboration_needs=tuple(dict.fromkeys(data.collaboration_needs)),
        review_touchpoints_per_week=data.review_touchpoints_per_week,
        expires_at=data.expires_at,
        revoked=False,
    )


def revoke_preference(preference: SharedPreference) -> SharedPreference:
    """Withdrawn data stays on record but is never used again (HC-T6)."""
    return preference.model_copy(update={"revoked": True, "disclosure_scope": ()})


class OfferInput(TsteModel):
    skill_ids: tuple[SkillId, ...] = Field(min_length=1, max_length=10)
    support_type: SupportType
    max_hours_per_week: float = Field(gt=0, le=20)
    expires_at: date | None = None
    # Off unless the person turns it on: a request may then ask for a time slot in a review
    # cycle (ADR-024 Q-6). Leaving it off is never held against anyone (HC-T6).
    allow_review_slots: bool = False


def build_offer(offer_id: str, person_id: str, data: OfferInput, *, revoked: bool) -> SupportOffer:
    return SupportOffer(
        offer_id=offer_id,
        expert_person_id=person_id,
        skill_ids=tuple(dict.fromkeys(data.skill_ids)),
        support_type=data.support_type,
        max_hours_per_week=data.max_hours_per_week,
        disclosure_scope=(
            (Purpose.EXPERT_SUPPORT, Purpose.REVIEW_COORDINATION)
            if data.allow_review_slots
            else (Purpose.EXPERT_SUPPORT,)
        ),
        expires_at=data.expires_at,
        revoked=revoked,
    )


class SupportPurpose(StrEnum):
    """What a request is for (UI-27). A fixed list: there is no free text, so a request never
    becomes a channel for private consultation."""

    REVIEW = "review"
    DESIGN_ADVICE = "design_advice"
    KICKOFF = "kickoff"
    KNOWLEDGE_TRANSFER = "knowledge_transfer"


class SupportSlot(TsteModel):
    """The exact time a request asks for, in one part of a review cycle (ADR-024 Q-4)."""

    cycle_id: Identifier
    part_id: Identifier
    start: AwareDatetime
    minutes: int = Field(gt=0, le=24 * 60)

    @field_validator("start")
    @classmethod
    def _in_utc(cls, value: datetime) -> datetime:
        return value.astimezone(UTC)


class SupportRequestInput(TsteModel):
    offer_id: Identifier
    role_id: Identifier
    hours_per_week: float = Field(gt=0, le=20)
    purpose: SupportPurpose | None = None
    needed_by: date | None = None
    # ADR-024 Q-4, all optional so a request without them means what it always meant.
    slot: SupportSlot | None = None
    answer_by: AwareDatetime | None = None
    valid_until: AwareDatetime | None = None

    @model_validator(mode="after")
    def _times_in_order(self) -> "SupportRequestInput":
        if self.answer_by and self.valid_until and self.valid_until < self.answer_by:
            raise ValueError("valid_until must not be before answer_by")
        return self


class AnswerResponse(StrEnum):
    ACCEPT = "accept"
    DECLINE = "decline"


class AnswerInput(TsteModel):
    response: AnswerResponse
    # With an accept on a request for a time slot: the person also confirms that the time is
    # really free now. Accepting alone never makes the slot count (ADR-024 Q-4).
    confirm_slot: bool = False
    expected_revision: int | None = Field(default=None, ge=1)


class RevokeInput(TsteModel):
    expected_revision: int | None = Field(default=None, ge=1)


class WithdrawInput(TsteModel):
    """The sender takes a request back. With the revision they read, a change made since is
    refused (409) rather than silently overwritten (ADR-024 Q-5)."""

    expected_revision: int | None = Field(default=None, ge=1)


class StaleWriteError(Exception):
    """The record changed after it was read; the write is refused and nothing is saved."""


class RetryReceipt(TsteModel):
    """What a write done under a retry key leaves behind (ADR-024 Q-5): hashes and ids only."""

    key_hash: str = Field(min_length=64, max_length=64)
    operation: str = Field(min_length=1, max_length=40)
    body_hash: str = Field(min_length=64, max_length=64)
    target_id: Identifier


class RequestState(StrEnum):
    """Where a request stands now. Derived when read, never stored (ADR-024 Q-5)."""

    PENDING = "pending"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    WITHDRAWN = "withdrawn"  # the sender took it back
    REVOKED = "revoked"  # the person took back their acceptance
    EXPIRED = "expired"  # unanswered by answer_by, or past valid_until


class StoredSupportRequest(TsteModel):
    """A support request with who asked and when. Acceptance is the expert's alone."""

    request: SupportRequest
    dataset_id: Identifier
    run_id: Identifier | None = None
    requested_by_role: TsteRole
    requested_by_id: ActorId | None = None
    created_at: datetime
    answered_at: datetime | None = None
    purpose: SupportPurpose | None = None
    needed_by: date | None = None
    # Set when the requester takes the request back. A withdrawn request is kept for the trail
    # but no longer reaches the engine: it holds no hours and blocks no new request.
    withdrawn_at: datetime | None = None
    # ADR-024. All optional and left out of the record while empty, like the v7 fields.
    # Set when the person takes back an acceptance: released once, kept for the trail.
    revoked_at: datetime | None = None
    slot: SupportSlot | None = None
    # When the person confirmed that the slot's time is really free (apart from accepting).
    slot_confirmed_at: datetime | None = None
    answer_by: datetime | None = None
    valid_until: datetime | None = None
    # Counts every change, so a write based on an older read is refused. Empty means 1.
    revision: int | None = Field(default=None, ge=1)

    @property
    def current_revision(self) -> int:
        return self.revision or 1

    def state(self, now: datetime) -> RequestState:
        if self.withdrawn_at is not None:
            return RequestState.WITHDRAWN
        if self.revoked_at is not None:
            return RequestState.REVOKED
        status = self.request.acceptance_status
        if status is AcceptanceStatus.DECLINED:
            return RequestState.DECLINED
        if status is AcceptanceStatus.PENDING:
            if self.answer_by is not None and now > self.answer_by:
                return RequestState.EXPIRED
            return RequestState.PENDING
        if self.valid_until is not None and now > self.valid_until:
            return RequestState.EXPIRED
        return RequestState.ACCEPTED

    def holds_hours(self, now: datetime) -> bool:
        """Whether it still takes hours from the expert's declared limit."""
        return self.state(now) in (RequestState.PENDING, RequestState.ACCEPTED)

    def slot_counts(self, now: datetime) -> bool:
        """Whether its slot is time the cycle may count: accepted, confirmed, not taken back,
        not expired. Anything less is at most "would cover it if confirmed"."""
        return (
            self.slot is not None
            and self.state(now) is RequestState.ACCEPTED
            and self.slot_confirmed_at is not None
        )


def committed_hours(requests: tuple[SupportRequest, ...], offer_id: str) -> float:
    """Hours already promised on an offer: accepted or still awaiting an answer."""
    return sum(
        r.hours_per_week
        for r in requests
        if r.offer_id == offer_id and r.acceptance_status is not AcceptanceStatus.DECLINED
    )
