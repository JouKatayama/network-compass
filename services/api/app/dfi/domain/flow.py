"""The only ways a judgment request can change (DFI-FR-006/007/010, ADR-018 §2).

Pure and deterministic: time comes in as an argument. Nothing here approves anything. An
outcome is a record of what a named person did, and a deadline passing changes nothing.
"""

from datetime import UTC, date
from typing import Literal

from pydantic import AwareDatetime

from app.dfi.domain.base import DfiModel, Identifier, Text
from app.dfi.domain.delegation import Delegation, delegation_applies
from app.dfi.domain.enums import (
    OPEN_STATUSES,
    REVIEWABLE_STATUSES,
    ClassificationState,
    EventType,
    JudgmentLevel,
    JudgmentStatus,
    ReasonCode,
)
from app.dfi.domain.policy import PolicySet, classify
from app.dfi.domain.request import JudgmentRequest, Reviewer, RevisionContent

S = JudgmentStatus
E = EventType

TRANSITIONS: dict[tuple[JudgmentStatus, EventType], JudgmentStatus] = {
    (S.DRAFT, E.SUBMIT): S.PENDING_REVIEW,
    (S.DRAFT, E.CANCEL): S.CANCELLED,
    (S.PENDING_REVIEW, E.REQUEST_INFORMATION): S.NEEDS_INFORMATION,
    (S.PENDING_REVIEW, E.ESCALATE): S.ESCALATION_REQUESTED,
    (S.PENDING_REVIEW, E.RECORD_AGREEMENT): S.AGREED_ON_RECORD,
    (S.PENDING_REVIEW, E.RECORD_DECLINE): S.DECLINED_ON_RECORD,
    (S.PENDING_REVIEW, E.WITHDRAW): S.WITHDRAWN,
    (S.NEEDS_INFORMATION, E.RESUBMIT): S.PENDING_REVIEW,
    (S.NEEDS_INFORMATION, E.WITHDRAW): S.WITHDRAWN,
    (S.ESCALATION_REQUESTED, E.REQUEST_INFORMATION): S.NEEDS_INFORMATION,
    (S.ESCALATION_REQUESTED, E.RECORD_AGREEMENT): S.AGREED_ON_RECORD,
    (S.ESCALATION_REQUESTED, E.RECORD_DECLINE): S.DECLINED_ON_RECORD,
    (S.ESCALATION_REQUESTED, E.WITHDRAW): S.WITHDRAWN,
}


class FlowError(ValueError):
    def __init__(self, code: ReasonCode, message: str) -> None:
        super().__init__(message)
        self.code = code


class JudgmentEvent(DfiModel):
    """Structured fields only. No question, reason text or name of a person's work is kept."""

    event_type: EventType
    old_status: JudgmentStatus
    new_status: JudgmentStatus
    actor_ref: Identifier
    revision: int
    policy_version: Identifier | None
    reason_code: ReasonCode | None
    occurred_at: AwareDatetime
    # Set when the reviewer acted under a recorded delegation (the id only, never its basis).
    delegation_id: Identifier | None = None


class Transition(DfiModel):
    request: JudgmentRequest
    event: JudgmentEvent


def is_overdue(request: JudgmentRequest, now: AwareDatetime) -> bool:
    """Derived from the deadline and the clock. It is never stored and never a status."""
    _clock(now)
    return request.status in OPEN_STATUSES and now > request.due_at


def _clock(now: AwareDatetime) -> None:
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("the clock must carry a time zone")


def _today(now: AwareDatetime) -> date:
    _clock(now)
    return now.astimezone(UTC).date()


def _need_reason(reason: str) -> None:
    if not reason or not reason.strip():
        raise FlowError(ReasonCode.INVALID_TRANSITION, "a reason is required")
    if len(reason.strip()) > 500:
        raise FlowError(ReasonCode.INVALID_TRANSITION, "the reason is too long")


def _next(request: JudgmentRequest, event_type: EventType) -> JudgmentStatus:
    status = TRANSITIONS.get((request.status, event_type))
    if status is None:
        raise FlowError(
            ReasonCode.INVALID_TRANSITION, f"{event_type} is not allowed from {request.status}"
        )
    return status


def _done(
    request: JudgmentRequest,
    event_type: EventType,
    *,
    actor_ref: str,
    now: AwareDatetime,
    reason_code: ReasonCode | None = None,
    update: dict[str, object] | None = None,
    delegation_id: str | None = None,
) -> Transition:
    _clock(now)
    new_status = _next(request, event_type)
    changed = request.model_copy(update={**(update or {}), "status": new_status})
    return Transition(
        request=changed,
        event=JudgmentEvent(
            event_type=event_type,
            old_status=request.status,
            new_status=new_status,
            actor_ref=actor_ref,
            revision=changed.revision,
            policy_version=changed.classification.policy_version
            if changed.classification
            else None,
            reason_code=reason_code,
            occurred_at=now,
            delegation_id=delegation_id,
        ),
    )


def _only_requester(request: JudgmentRequest, actor_ref: str) -> None:
    if actor_ref != request.requester_ref:
        raise FlowError(ReasonCode.ACTOR_NOT_PERMITTED, "only the requester may do this")


def _authorize_review(
    request: JudgmentRequest, reviewer: Reviewer, now: AwareDatetime
) -> Delegation | None:
    """Who may review: the owner of the rule that applied, never the requester, never a guess."""
    classification = request.classification
    if classification is None:
        raise FlowError(ReasonCode.INVALID_TRANSITION, "the request has not been submitted")
    if classification.state is ClassificationState.NEEDS_POLICY_REVIEW:
        raise FlowError(
            classification.reason_codes[0], "no confirmed policy applies, so nobody may review it"
        )
    if classification.proposed_level is JudgmentLevel.L4:
        raise FlowError(
            ReasonCode.SECURITY_OR_CONTRACT_GATE,
            "this needs the formal approval route; it is not recorded here",
        )
    if reviewer.reviewer_ref == request.requester_ref:
        raise FlowError(
            ReasonCode.ACTOR_NOT_PERMITTED, "a requester cannot review their own request"
        )
    if reviewer.role in reviewing_roles(request):
        return None
    if reviewer.delegation is not None and _delegation_covers(
        request, reviewer.delegation, reviewer, now
    ):
        return reviewer.delegation
    raise FlowError(ReasonCode.ACTOR_NOT_PERMITTED, "this role does not own the judgment")


def _delegation_covers(
    request: JudgmentRequest, delegation: Delegation, reviewer: Reviewer, now: AwareDatetime
) -> bool:
    classification = request.classification
    return delegation_applies(
        delegation,
        reviewer_ref=reviewer.reviewer_ref,
        requester_ref=request.requester_ref,
        project_ref=request.project_ref,
        level=classification.proposed_level if classification else None,
        owning_roles=reviewing_roles(request),
        now=now,
    )


def usable_delegation(
    request: JudgmentRequest,
    delegations: tuple[Delegation, ...],
    reviewer_ref: str,
    now: AwareDatetime,
) -> Delegation | None:
    """The first recorded delegation that lets this person review this request right now."""
    probe = Reviewer(reviewer_ref=reviewer_ref, role="-")
    return next((d for d in delegations if _delegation_covers(request, d, probe, now)), None)


def reviewing_roles(request: JudgmentRequest) -> frozenset[str]:
    """Roles that may review it now. Empty when no confirmed policy or a formal route applies."""
    classification = request.classification
    if (
        classification is None
        or classification.state is not ClassificationState.CLASSIFIED
        or classification.proposed_level is JudgmentLevel.L4
        or classification.owner_role is None
    ):
        return frozenset()
    roles = {classification.owner_role}
    if (
        request.status is JudgmentStatus.ESCALATION_REQUESTED
        and classification.escalation_owner_role is not None
    ):
        roles.add(classification.escalation_owner_role)
    return frozenset(roles)


def may_review(request: JudgmentRequest, reviewer: Reviewer, now: AwareDatetime) -> bool:
    if request.status not in REVIEWABLE_STATUSES:
        return False
    try:
        _authorize_review(request, reviewer, now)
    except FlowError:
        return False
    return True


def submit(
    request: JudgmentRequest, *, actor_ref: str, policy: PolicySet, now: AwareDatetime
) -> Transition:
    _only_requester(request, actor_ref)
    classification = classify(
        decision_type=request.decision_type,
        risk_flags=request.risk_flags,
        policy=policy,
        on=_today(now),
    )
    return _done(
        request, E.SUBMIT, actor_ref=actor_ref, now=now, update={"classification": classification}
    )


def cancel(request: JudgmentRequest, *, actor_ref: str, now: AwareDatetime) -> Transition:
    _only_requester(request, actor_ref)
    return _done(request, E.CANCEL, actor_ref=actor_ref, now=now)


def withdraw(request: JudgmentRequest, *, actor_ref: str, now: AwareDatetime) -> Transition:
    _only_requester(request, actor_ref)
    return _done(request, E.WITHDRAW, actor_ref=actor_ref, now=now)


def request_information(
    request: JudgmentRequest, *, reviewer: Reviewer, reason: Text, now: AwareDatetime
) -> Transition:
    """The reason is required here and is shown to the requester; it is not stored in the event."""
    _need_reason(reason)
    _next(request, E.REQUEST_INFORMATION)
    used = _authorize_review(request, reviewer, now)
    return _done(
        request,
        E.REQUEST_INFORMATION,
        actor_ref=reviewer.reviewer_ref,
        now=now,
        update={"review_note": reason.strip()},
        delegation_id=used.delegation_id if used else None,
    )


def resubmit(
    request: JudgmentRequest,
    *,
    actor_ref: str,
    content: RevisionContent,
    policy: PolicySet,
    now: AwareDatetime,
) -> Transition:
    """A new revision. Nothing decided about an earlier revision carries over to it."""
    _only_requester(request, actor_ref)
    _next(request, E.RESUBMIT)
    classification = classify(
        decision_type=content.decision_type,
        risk_flags=content.risk_flags,
        policy=policy,
        on=_today(now),
    )
    return _done(
        request,
        E.RESUBMIT,
        actor_ref=actor_ref,
        now=now,
        reason_code=ReasonCode.REQUEST_REVISED,
        update={
            "question": content.question,
            "decision_type": content.decision_type,
            "risk_flags": content.risk_flags,
            "options": content.options,
            "source_refs": content.source_refs,
            "purpose": content.purpose,
            "impact_if_undecided": content.impact_if_undecided,
            "due_at": content.due_at,
            "revision": request.revision + 1,
            "classification": classification,
            "review_note": None,
        },
    )


def escalate(
    request: JudgmentRequest,
    *,
    actor_ref: str,
    reason: Literal[ReasonCode.DUE_DATE_PASSED, ReasonCode.AUTHORITY_NOT_FOUND],
    now: AwareDatetime,
) -> Transition:
    """Asks the registered next owner to look. It is not an approval, and it is not a guess."""
    _next(request, E.ESCALATE)
    classification = request.classification
    if (
        classification is None
        or classification.state is not ClassificationState.CLASSIFIED
        or classification.escalation_owner_role is None
    ):
        raise FlowError(
            ReasonCode.AUTHORITY_NOT_FOUND, "no escalation route is registered, so it stays pending"
        )
    if reason is ReasonCode.DUE_DATE_PASSED and not is_overdue(request, now):
        raise FlowError(ReasonCode.INVALID_TRANSITION, "the deadline has not passed")
    return _done(request, E.ESCALATE, actor_ref=actor_ref, now=now, reason_code=reason)


def _record(
    request: JudgmentRequest,
    event_type: EventType,
    *,
    reviewer: Reviewer,
    expected_revision: int,
    now: AwareDatetime,
    note: str | None = None,
) -> Transition:
    if request.status not in REVIEWABLE_STATUSES:
        raise FlowError(
            ReasonCode.INVALID_TRANSITION, f"a judgment cannot be recorded from {request.status}"
        )
    if expected_revision != request.revision:
        raise FlowError(
            ReasonCode.REQUEST_REVISED, "the request changed after it was looked at; look again"
        )
    used = _authorize_review(request, reviewer, now)
    return _done(
        request,
        event_type,
        actor_ref=reviewer.reviewer_ref,
        now=now,
        update={"review_note": note} if note is not None else None,
        delegation_id=used.delegation_id if used else None,
    )


def record_agreement(
    request: JudgmentRequest, *, reviewer: Reviewer, expected_revision: int, now: AwareDatetime
) -> Transition:
    return _record(
        request, E.RECORD_AGREEMENT, reviewer=reviewer, expected_revision=expected_revision, now=now
    )


def record_decline(
    request: JudgmentRequest,
    *,
    reviewer: Reviewer,
    expected_revision: int,
    reason: Text,
    now: AwareDatetime,
) -> Transition:
    """A reason is required, and is shown to the requester. It is not stored in the event."""
    _need_reason(reason)
    return _record(
        request,
        E.RECORD_DECLINE,
        reviewer=reviewer,
        expected_revision=expected_revision,
        now=now,
        note=reason.strip(),
    )
