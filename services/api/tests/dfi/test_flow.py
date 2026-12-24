from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from app.dfi.domain.enums import (
    OPEN_STATUSES,
    ClassificationState,
    EventType,
    JudgmentLevel,
    JudgmentStatus,
    ReasonCode,
    RiskFlag,
)
from app.dfi.domain.flow import (
    TRANSITIONS,
    FlowError,
    JudgmentEvent,
    cancel,
    escalate,
    is_overdue,
    record_agreement,
    record_decline,
    request_information,
    resubmit,
    submit,
    withdraw,
)
from app.dfi.domain.request import JudgmentRequest, Reviewer, RevisionContent
from tests.dfi.support import DUE, NOW, PEER, PL, POLICY, REQUESTER, SPONSOR, draft, pending

S = JudgmentStatus
LATER = DUE + timedelta(hours=1)


@contextmanager
def refused(code: ReasonCode) -> Iterator[None]:
    with pytest.raises(FlowError) as caught:
        yield
    assert caught.value.code is code


def content(**changes: object) -> RevisionContent:
    base: dict[str, object] = {
        "question": "検証対象を1案件に絞って追加するか",
        "decision_type": "verification_scope_change",
        "due_at": DUE + timedelta(days=1),
    }
    return RevisionContent.model_validate({**base, **changes})


def asking() -> JudgmentRequest:
    return request_information(pending(), reviewer=PL, reason="利用条件が不明", now=NOW).request


# ---- submitting ----


def test_submitting_classifies_with_the_policy_version_and_leaves_the_original_alone() -> None:
    original = draft()
    moved = submit(original, actor_ref=REQUESTER, policy=POLICY, now=NOW)
    assert original.status is S.DRAFT
    assert original.classification is None
    assert moved.request.status is S.PENDING_REVIEW
    assert moved.request.classification is not None
    assert moved.request.classification.proposed_level is JudgmentLevel.L3
    assert moved.event.policy_version == "dfi-policy-v1"
    assert (moved.event.old_status, moved.event.new_status) == (S.DRAFT, S.PENDING_REVIEW)


def test_submitting_twice_is_refused_and_makes_no_second_event() -> None:
    again = pending()
    with refused(ReasonCode.INVALID_TRANSITION):
        submit(again, actor_ref=REQUESTER, policy=POLICY, now=NOW)


def test_only_the_requester_can_submit_withdraw_or_cancel() -> None:
    with refused(ReasonCode.ACTOR_NOT_PERMITTED):
        submit(draft(), actor_ref="someone-else", policy=POLICY, now=NOW)
    with refused(ReasonCode.ACTOR_NOT_PERMITTED):
        withdraw(pending(), actor_ref="someone-else", now=NOW)
    with refused(ReasonCode.ACTOR_NOT_PERMITTED):
        cancel(draft(), actor_ref="someone-else", now=NOW)


def test_a_request_with_no_confirmed_policy_can_be_submitted_but_not_reviewed() -> None:
    unknown = submit(draft("something_new"), actor_ref=REQUESTER, policy=POLICY, now=NOW).request
    assert unknown.classification is not None
    assert unknown.classification.state is ClassificationState.NEEDS_POLICY_REVIEW
    with refused(ReasonCode.POLICY_UNDEFINED):
        record_agreement(unknown, reviewer=PL, expected_revision=1, now=NOW)
    with refused(ReasonCode.POLICY_UNDEFINED):
        request_information(unknown, reviewer=PL, reason="x", now=NOW)
    assert withdraw(unknown, actor_ref=REQUESTER, now=NOW).request.status is S.WITHDRAWN


def test_a_naive_clock_is_refused() -> None:
    with pytest.raises(ValueError, match="time zone"):
        submit(draft(), actor_ref=REQUESTER, policy=POLICY, now=datetime(2026, 11, 17, 9, 0))
    with pytest.raises(ValueError, match="time zone"):
        is_overdue(pending(), datetime(2026, 11, 17, 9, 0))
    with pytest.raises(ValidationError):
        draft(due_at=datetime(2026, 11, 19, 9, 0))


def test_the_policy_day_is_taken_in_utc() -> None:
    # 2026-01-01 00:30 in +09:00 is still 2025-12-31 in UTC, before every rule starts.
    early = datetime(2026, 1, 1, 0, 30, tzinfo=timezone(timedelta(hours=9)))
    moved = submit(draft(), actor_ref=REQUESTER, policy=POLICY, now=early).request
    assert moved.classification is not None
    assert moved.classification.state is ClassificationState.NEEDS_POLICY_REVIEW
    on_time = early + timedelta(hours=9)  # 2026-01-01 00:30 UTC
    moved = submit(draft(), actor_ref=REQUESTER, policy=POLICY, now=on_time).request
    assert moved.classification is not None
    assert moved.classification.proposed_level is JudgmentLevel.L3


# ---- a deadline is not an answer ----


def test_a_passed_deadline_marks_it_overdue_and_changes_nothing_else() -> None:
    request = pending()
    assert is_overdue(request, DUE) is False
    assert is_overdue(request, LATER) is True
    assert request.status is S.PENDING_REVIEW
    assert request.model_dump() == pending().model_dump()


def test_overdue_is_derived_only_for_requests_still_waiting() -> None:
    assert is_overdue(draft(), LATER) is False
    done = record_agreement(pending(), reviewer=PL, expected_revision=1, now=NOW).request
    assert is_overdue(done, LATER) is False
    assert is_overdue(asking(), LATER) is True
    assert {s for s in S if is_overdue(draft().model_copy(update={"status": s}), LATER)} == set(
        OPEN_STATUSES
    )


def test_no_amount_of_waiting_makes_a_request_agreed() -> None:
    request = pending()
    for hours in (1, 24, 24 * 365):
        assert is_overdue(request, DUE + timedelta(hours=hours)) is True
        assert request.status is not S.AGREED_ON_RECORD
    with refused(ReasonCode.INVALID_TRANSITION):
        record_agreement(draft(), reviewer=PL, expected_revision=1, now=LATER)


# ---- information, revisions ----


def test_asking_for_information_needs_a_reason_and_moves_the_request() -> None:
    with refused(ReasonCode.INVALID_TRANSITION):
        request_information(pending(), reviewer=PL, reason="  ", now=NOW)
    moved = request_information(pending(), reviewer=PL, reason="利用条件が不明", now=NOW)
    assert moved.request.status is S.NEEDS_INFORMATION
    assert moved.event.event_type is EventType.REQUEST_INFORMATION


def test_answering_makes_a_new_revision_and_classifies_it_again() -> None:
    moved = resubmit(
        asking(),
        actor_ref=REQUESTER,
        content=content(decision_type="priority_change"),
        policy=POLICY,
        now=NOW,
    )
    assert (moved.request.status, moved.request.revision) == (S.PENDING_REVIEW, 2)
    assert moved.request.classification is not None
    assert moved.request.classification.policy_rule_id == "synthetic-policy-l3-02"
    assert moved.request.question == "検証対象を1案件に絞って追加するか"
    assert moved.event.reason_code is ReasonCode.REQUEST_REVISED
    assert moved.event.revision == 2


def test_a_new_revision_can_raise_the_class_of_the_judgment() -> None:
    moved = resubmit(
        asking(),
        actor_ref=REQUESTER,
        content=content(risk_flags=(RiskFlag.CONTRACT,)),
        policy=POLICY,
        now=NOW,
    )
    assert moved.request.classification is not None
    assert moved.request.classification.proposed_level is JudgmentLevel.L4


def test_a_look_at_an_older_revision_cannot_be_recorded_against_the_new_one() -> None:
    revised = resubmit(
        asking(), actor_ref=REQUESTER, content=content(), policy=POLICY, now=NOW
    ).request
    with refused(ReasonCode.REQUEST_REVISED):
        record_agreement(revised, reviewer=PL, expected_revision=1, now=NOW)
    with refused(ReasonCode.REQUEST_REVISED):
        record_decline(revised, reviewer=PL, expected_revision=1, reason="x", now=NOW)
    agreed = record_agreement(revised, reviewer=PL, expected_revision=2, now=NOW)
    assert agreed.request.status is S.AGREED_ON_RECORD
    assert agreed.event.revision == 2


def test_only_the_requester_answers_and_only_when_information_was_asked_for() -> None:
    with refused(ReasonCode.ACTOR_NOT_PERMITTED):
        resubmit(asking(), actor_ref="other", content=content(), policy=POLICY, now=NOW)
    with refused(ReasonCode.INVALID_TRANSITION):
        resubmit(pending(), actor_ref=REQUESTER, content=content(), policy=POLICY, now=NOW)


# ---- who may record a judgment ----


def test_the_owner_of_the_rule_can_agree_or_decline_and_the_record_says_who_and_when() -> None:
    agreed = record_agreement(pending(), reviewer=PL, expected_revision=1, now=NOW)
    assert agreed.request.status is S.AGREED_ON_RECORD
    assert (agreed.event.actor_ref, agreed.event.occurred_at) == ("m-pl", NOW)
    declined = record_decline(
        pending(), reviewer=PL, expected_revision=1, reason="範囲が広すぎる", now=NOW
    )
    assert declined.request.status is S.DECLINED_ON_RECORD


def test_declining_needs_a_reason() -> None:
    with refused(ReasonCode.INVALID_TRANSITION):
        record_decline(pending(), reviewer=PL, expected_revision=1, reason="", now=NOW)


def test_a_requester_cannot_review_their_own_request_even_with_the_right_role() -> None:
    self_review = Reviewer(reviewer_ref=REQUESTER, role="pl")
    with refused(ReasonCode.ACTOR_NOT_PERMITTED):
        record_agreement(pending(), reviewer=self_review, expected_revision=1, now=NOW)


@pytest.mark.parametrize("who", [PEER, SPONSOR, Reviewer(reviewer_ref="m-x", role="requester")])
def test_a_role_that_does_not_own_the_judgment_cannot_record_it(who: Reviewer) -> None:
    with refused(ReasonCode.ACTOR_NOT_PERMITTED):
        record_agreement(pending(), reviewer=who, expected_revision=1, now=NOW)


def test_a_formal_approval_is_never_recorded_here() -> None:
    gated = pending(risk_flags=(RiskFlag.SECURITY,))
    for who in (PL, SPONSOR, PEER):
        with refused(ReasonCode.SECURITY_OR_CONTRACT_GATE):
            record_agreement(gated, reviewer=who, expected_revision=1, now=NOW)
        with refused(ReasonCode.SECURITY_OR_CONTRACT_GATE):
            record_decline(gated, reviewer=who, expected_revision=1, reason="x", now=NOW)
    assert gated.status is S.PENDING_REVIEW


def test_a_finished_request_is_reported_as_finished_before_anything_else_is_checked() -> None:
    done = record_agreement(pending(), reviewer=PL, expected_revision=1, now=NOW).request
    with refused(ReasonCode.INVALID_TRANSITION):
        record_agreement(done, reviewer=PEER, expected_revision=9, now=NOW)
    with refused(ReasonCode.INVALID_TRANSITION):
        record_decline(done, reviewer=PEER, expected_revision=9, reason="x", now=NOW)


def test_a_finished_request_cannot_be_recorded_again() -> None:
    done = record_agreement(pending(), reviewer=PL, expected_revision=1, now=NOW).request
    with refused(ReasonCode.INVALID_TRANSITION):
        record_agreement(done, reviewer=PL, expected_revision=1, now=NOW)
    with refused(ReasonCode.INVALID_TRANSITION):
        record_decline(done, reviewer=PL, expected_revision=1, reason="x", now=NOW)


# ---- escalation ----


def test_escalating_asks_the_registered_next_owner_and_is_not_an_agreement() -> None:
    moved = escalate(pending(), actor_ref="system", reason=ReasonCode.DUE_DATE_PASSED, now=LATER)
    assert moved.request.status is S.ESCALATION_REQUESTED
    assert moved.event.reason_code is ReasonCode.DUE_DATE_PASSED
    # an escalation records no outcome
    assert moved.request.status not in {S.AGREED_ON_RECORD, S.DECLINED_ON_RECORD}


def test_escalating_for_a_deadline_needs_the_deadline_to_have_passed() -> None:
    with refused(ReasonCode.INVALID_TRANSITION):
        escalate(pending(), actor_ref="system", reason=ReasonCode.DUE_DATE_PASSED, now=NOW)
    moved = escalate(pending(), actor_ref="system", reason=ReasonCode.AUTHORITY_NOT_FOUND, now=NOW)
    assert moved.request.status is S.ESCALATION_REQUESTED


def test_without_a_registered_route_the_request_stays_where_it_is() -> None:
    no_route = pending("priority_change")
    with refused(ReasonCode.AUTHORITY_NOT_FOUND):
        escalate(no_route, actor_ref="system", reason=ReasonCode.DUE_DATE_PASSED, now=LATER)
    with refused(ReasonCode.AUTHORITY_NOT_FOUND):
        escalate(
            pending(risk_flags=(RiskFlag.BUDGET,)),
            actor_ref="system",
            reason=ReasonCode.DUE_DATE_PASSED,
            now=LATER,
        )
    assert no_route.status is S.PENDING_REVIEW


def test_only_an_escalated_request_can_be_recorded_by_the_escalation_owner() -> None:
    with refused(ReasonCode.ACTOR_NOT_PERMITTED):
        record_agreement(pending(), reviewer=SPONSOR, expected_revision=1, now=LATER)
    escalated = escalate(
        pending(), actor_ref="system", reason=ReasonCode.DUE_DATE_PASSED, now=LATER
    ).request
    agreed = record_agreement(escalated, reviewer=SPONSOR, expected_revision=1, now=LATER)
    assert agreed.request.status is S.AGREED_ON_RECORD
    assert record_agreement(escalated, reviewer=PL, expected_revision=1, now=LATER)


def test_an_escalated_request_is_still_overdue_until_someone_records_it() -> None:
    escalated = escalate(
        pending(), actor_ref="system", reason=ReasonCode.DUE_DATE_PASSED, now=LATER
    ).request
    assert is_overdue(escalated, LATER) is True


# ---- the transition table ----


def test_the_transition_table_is_exactly_this() -> None:
    assert {(a.value, e.value): b.value for (a, e), b in TRANSITIONS.items()} == {
        ("draft", "submit"): "pending_review",
        ("draft", "cancel"): "cancelled",
        ("pending_review", "request_information"): "needs_information",
        ("pending_review", "escalate"): "escalation_requested",
        ("pending_review", "record_agreement"): "agreed_on_record",
        ("pending_review", "record_decline"): "declined_on_record",
        ("pending_review", "withdraw"): "withdrawn",
        ("needs_information", "resubmit"): "pending_review",
        ("needs_information", "withdraw"): "withdrawn",
        ("escalation_requested", "request_information"): "needs_information",
        ("escalation_requested", "record_agreement"): "agreed_on_record",
        ("escalation_requested", "record_decline"): "declined_on_record",
        ("escalation_requested", "withdraw"): "withdrawn",
    }


def test_nothing_leaves_a_finished_state_and_nothing_enters_by_waiting() -> None:
    finished = {S.AGREED_ON_RECORD, S.DECLINED_ON_RECORD, S.WITHDRAWN, S.CANCELLED}
    assert not {a for (a, _), _ in TRANSITIONS.items()} & finished
    assert {e for (_, e) in TRANSITIONS} == set(EventType)
    assert all(e.value not in {"timeout", "expire", "overdue", "auto_approve"} for e in EventType)


def test_a_finished_request_cannot_be_withdrawn_or_cancelled() -> None:
    done = withdraw(pending(), actor_ref=REQUESTER, now=NOW).request
    with refused(ReasonCode.INVALID_TRANSITION):
        withdraw(done, actor_ref=REQUESTER, now=NOW)
    with refused(ReasonCode.INVALID_TRANSITION):
        cancel(pending(), actor_ref=REQUESTER, now=NOW)


# ---- what an event keeps ----


def test_an_event_keeps_structured_fields_only() -> None:
    assert set(JudgmentEvent.model_fields) == {
        "event_type",
        "old_status",
        "new_status",
        "actor_ref",
        "revision",
        "policy_version",
        "reason_code",
        "occurred_at",
        "delegation_id",
    }
    moved = request_information(pending(), reviewer=PL, reason="利用条件が不明", now=NOW)
    assert "利用条件が不明" not in moved.event.model_dump_json()
    assert "合成データの検証対象" not in moved.event.model_dump_json()


def test_a_request_says_it_is_synthetic_and_shadow_and_cannot_say_otherwise() -> None:
    assert (draft().data_class, draft().mode) == ("synthetic", "shadow")
    with pytest.raises(ValidationError):
        JudgmentRequest.model_validate({**draft().model_dump(), "data_class": "real"})
    with pytest.raises(ValidationError):
        JudgmentRequest.model_validate({**draft().model_dump(), "mode": "live"})


def test_the_same_inputs_give_the_same_results() -> None:
    first = submit(draft(), actor_ref=REQUESTER, policy=POLICY, now=NOW)
    second = submit(draft(), actor_ref=REQUESTER, policy=POLICY, now=NOW)
    assert first == second
