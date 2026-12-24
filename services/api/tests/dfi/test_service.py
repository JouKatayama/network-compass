from collections.abc import Callable

import pytest

from app.dfi.application.access import AccessDeniedError
from app.dfi.application.service import UnknownRequestError
from app.dfi.domain.enums import JudgmentStatus as S
from app.dfi.domain.enums import ReasonCode, RiskFlag
from app.dfi.domain.flow import FlowError
from app.dfi.domain.governance import AuditOutcome, DfiAction, DfiRole
from app.dfi.domain.request import RevisionContent
from tests.dfi.fakes import World, new_judgment
from tests.dfi.support import DUE

R = DfiRole


def world_with_pending(
    decision_type: str = "verification_scope_change", **changes: object
) -> tuple[World, str]:
    world = World()
    maker = world.service(R.MEMBER, "m-requester")
    created = maker.create(new_judgment(decision_type, **changes))
    maker.submit(created.request.request_id)
    return world, created.request.request_id


# ---- who can see what ----


def test_a_draft_is_seen_only_by_its_requester() -> None:
    world = World()
    created = world.service(R.MEMBER, "m-requester").create(new_judgment())
    request_id = created.request.request_id
    assert created.is_mine and created.request.status is S.DRAFT
    for role, who in ((R.PL, "m-pl"), (R.MEMBER, "m-other"), (R.SPONSOR, "m-sponsor")):
        with pytest.raises(UnknownRequestError):
            world.service(role, who).get(request_id)
        assert world.service(role, who).inbox() == ()


def test_only_the_role_that_owns_the_judgment_sees_it_and_can_review() -> None:
    world, request_id = world_with_pending()
    pl = world.service(R.PL, "m-pl").get(request_id)
    assert (pl.can_review, pl.is_mine) == (True, False)
    for role, who in ((R.PEER_REVIEWER, "m-peer"), (R.SPONSOR, "m-sponsor")):
        with pytest.raises(UnknownRequestError):
            world.service(role, who).get(request_id)
    mine = world.service(R.MEMBER, "m-requester").get(request_id)
    assert (mine.can_review, mine.is_mine) == (False, True)


def test_a_stranger_cannot_read_or_change_anyone_elses_request_and_learns_nothing() -> None:
    world, request_id = world_with_pending()
    stranger = world.service(R.MEMBER, "m-other")
    for call in (
        lambda: stranger.get(request_id),
        lambda: stranger.history(request_id),
        lambda: stranger.withdraw(request_id),
        lambda: stranger.submit(request_id),
    ):
        with pytest.raises(UnknownRequestError):
            call()
    with pytest.raises(UnknownRequestError):
        stranger.get("jdg-does-not-exist")
    assert world.requests.rows[request_id].status is S.PENDING_REVIEW


def test_a_request_nobody_can_review_is_visible_only_to_its_requester() -> None:
    for kind in (
        dict(decision_type="something_new"),
        dict(decision_type="internal_doc_structure", risk_flags=(RiskFlag.CONTRACT,)),
    ):
        world, request_id = world_with_pending(**kind)
        assert world.service(R.PL, "m-pl").inbox() == ()
        assert world.service(R.MEMBER, "m-requester").get(request_id).can_review is False


def test_the_inbox_lists_what_is_visible_ordered_by_deadline() -> None:
    world = World()
    maker = world.service(R.MEMBER, "m-requester")
    late = maker.create(new_judgment(due_at=DUE.replace(day=DUE.day + 3))).request.request_id
    soon = maker.create(new_judgment()).request.request_id
    other = world.service(R.MEMBER, "m-other").create(new_judgment()).request.request_id
    assert [v.request.request_id for v in maker.inbox()] == [soon, late]
    assert other not in [v.request.request_id for v in maker.inbox()]
    for request_id in (late, soon):
        maker.submit(request_id)
    assert [v.request.request_id for v in world.service(R.PL, "m-pl").inbox()] == [soon, late]


# ---- permissions by role ----


def test_administrators_see_the_audit_trail_and_never_the_requests() -> None:
    world, request_id = world_with_pending()
    admin = world.service(R.ADMIN, "a-admin")
    with pytest.raises(AccessDeniedError):
        admin.get(request_id)
    with pytest.raises(AccessDeniedError):
        admin.inbox()
    with pytest.raises(AccessDeniedError):
        admin.create(new_judgment())


def test_a_member_cannot_review() -> None:
    world, request_id = world_with_pending()
    member = world.service(R.MEMBER, "m-colleague")
    calls: tuple[Callable[[], object], ...] = (
        lambda: member.record_agreement(request_id, 1),
        lambda: member.record_decline(request_id, 1, "x"),
        lambda: member.request_information(request_id, "x"),
    )
    for call in calls:
        with pytest.raises(AccessDeniedError):
            call()


# ---- the flow, seen from each side ----


def test_a_review_changes_the_request_for_the_requester_and_leaves_a_history() -> None:
    world, request_id = world_with_pending()
    done = world.service(R.PL, "m-pl").record_agreement(request_id, 1)
    assert done.request.status is S.AGREED_ON_RECORD
    assert done.can_review is False
    seen = world.service(R.MEMBER, "m-requester").get(request_id)
    assert seen.request.status is S.AGREED_ON_RECORD
    history = world.service(R.MEMBER, "m-requester").history(request_id)
    assert [e.new_status for e in history] == [S.PENDING_REVIEW, S.AGREED_ON_RECORD]
    assert [e.actor_ref for e in history] == ["m-requester", "m-pl"]
    with pytest.raises(UnknownRequestError):
        world.service(R.PL, "m-pl").get(request_id)


def test_the_reviewers_note_reaches_the_requester_and_never_the_history() -> None:
    world, request_id = world_with_pending()
    world.service(R.PL, "m-pl").request_information(request_id, "利用条件を教えてください")
    seen = world.service(R.MEMBER, "m-requester").get(request_id)
    assert seen.request.status is S.NEEDS_INFORMATION
    assert seen.request.review_note == "利用条件を教えてください"
    events = world.service(R.MEMBER, "m-requester").history(request_id)
    assert all("利用条件" not in e.model_dump_json() for e in events)
    answered = world.service(R.MEMBER, "m-requester").resubmit(
        request_id,
        RevisionContent(
            question="利用条件は A 案件のみです。追加するか",
            decision_type="verification_scope_change",
            due_at=DUE,
        ),
    )
    assert (answered.request.revision, answered.request.review_note) == (2, None)
    assert world.service(R.PL, "m-pl").get(request_id).request.revision == 2


def test_a_decline_carries_its_reason_to_the_requester() -> None:
    world, request_id = world_with_pending()
    world.service(R.PL, "m-pl").record_decline(request_id, 1, "範囲が広すぎる")
    seen = world.service(R.MEMBER, "m-requester").get(request_id)
    assert (seen.request.status, seen.request.review_note) == (
        S.DECLINED_ON_RECORD,
        "範囲が広すぎる",
    )


def test_a_review_of_an_older_revision_is_refused_and_changes_nothing() -> None:
    world, request_id = world_with_pending()
    world.service(R.PL, "m-pl").request_information(request_id, "x")
    world.service(R.MEMBER, "m-requester").resubmit(
        request_id,
        RevisionContent(
            question="修正した問い", decision_type="verification_scope_change", due_at=DUE
        ),
    )
    with pytest.raises(FlowError) as caught:
        world.service(R.PL, "m-pl").record_agreement(request_id, 1)
    assert caught.value.code is ReasonCode.REQUEST_REVISED
    assert world.requests.rows[request_id].status is S.PENDING_REVIEW


def test_the_requester_withdraws_and_a_finished_request_stays_finished() -> None:
    world, request_id = world_with_pending()
    maker = world.service(R.MEMBER, "m-requester")
    assert maker.withdraw(request_id).request.status is S.WITHDRAWN
    with pytest.raises(FlowError):
        maker.submit(request_id)
    with pytest.raises(UnknownRequestError):
        world.service(R.PL, "m-pl").get(request_id)


# ---- deadlines ----


def test_a_passed_deadline_shows_as_overdue_and_changes_no_status() -> None:
    world, request_id = world_with_pending()
    before = world.service(R.MEMBER, "m-requester").get(request_id)
    assert before.overdue is False
    world.pass_deadline()
    after = world.service(R.MEMBER, "m-requester").get(request_id)
    assert after.overdue is True
    assert after.request.status is S.PENDING_REVIEW
    assert world.service(R.PL, "m-pl").get(request_id).overdue is True


def test_escalation_moves_it_to_the_registered_next_owner_who_can_then_record() -> None:
    world, request_id = world_with_pending()
    sponsor = world.service(R.SPONSOR, "m-sponsor")
    with pytest.raises(UnknownRequestError):
        sponsor.get(request_id)
    world.pass_deadline()
    asked = world.service(R.MEMBER, "m-requester").escalate(request_id, ReasonCode.DUE_DATE_PASSED)
    assert asked.request.status is S.ESCALATION_REQUESTED
    assert sponsor.get(request_id).can_review is True
    assert world.service(R.PL, "m-pl").get(request_id).can_review is True
    done = sponsor.record_agreement(request_id, 1)
    assert done.request.status is S.AGREED_ON_RECORD


def test_a_request_with_no_escalation_route_stays_pending() -> None:
    world, request_id = world_with_pending("priority_change")
    world.pass_deadline()
    with pytest.raises(FlowError) as caught:
        world.service(R.MEMBER, "m-requester").escalate(request_id, ReasonCode.DUE_DATE_PASSED)
    assert caught.value.code is ReasonCode.AUTHORITY_NOT_FOUND
    assert world.requests.rows[request_id].status is S.PENDING_REVIEW


# ---- the audit trail ----


def test_every_attempt_is_recorded_allowed_or_denied_without_any_content() -> None:
    world, request_id = world_with_pending()
    with pytest.raises(AccessDeniedError):
        world.service(R.MEMBER, "m-colleague").record_agreement(request_id, 1)
    with pytest.raises(UnknownRequestError):
        world.service(R.MEMBER, "m-other").get(request_id)
    world.service(R.PL, "m-pl").record_agreement(request_id, 1)
    outcomes = {(e.actor_id, e.action, e.outcome) for e in world.audit.rows}
    assert ("m-colleague", DfiAction.REVIEW_REQUEST, AuditOutcome.DENIED) in outcomes
    assert ("m-other", DfiAction.VIEW_REQUEST, AuditOutcome.DENIED) in outcomes
    assert ("m-pl", DfiAction.REVIEW_REQUEST, AuditOutcome.ALLOWED) in outcomes
    dumped = " ".join(e.model_dump_json() for e in world.audit.rows)
    assert "合成データの検証対象" not in dumped


def test_only_an_administrator_reads_the_trail() -> None:
    world, _ = world_with_pending()
    assert world.service(R.ADMIN, "a-admin")._gate.recent(10)


# ---- defence in depth ----


def test_an_administrator_is_refused_not_told_the_request_is_missing() -> None:
    world, request_id = world_with_pending()
    admin = world.service(R.ADMIN, "a-admin")
    calls: tuple[Callable[[], object], ...] = (
        lambda: admin.withdraw(request_id),
        lambda: admin.cancel(request_id),
        lambda: admin.submit(request_id),
    )
    for call in calls:
        with pytest.raises(AccessDeniedError):
            call()


def test_a_formal_route_level_is_never_reviewable_even_if_an_owner_is_set() -> None:
    from app.dfi.domain.enums import ClassificationState, JudgmentLevel
    from app.dfi.domain.flow import reviewing_roles

    world, request_id = world_with_pending()
    request = world.requests.rows[request_id]
    assert request.classification is not None
    assert reviewing_roles(request) == {"pl"}
    forced = request.model_copy(
        update={
            "classification": request.classification.model_copy(
                update={
                    "state": ClassificationState.CLASSIFIED,
                    "proposed_level": JudgmentLevel.L4,
                    "owner_role": "pl",
                }
            )
        }
    )
    assert reviewing_roles(forced) == frozenset()


def test_a_reason_longer_than_the_limit_is_refused_by_the_flow_itself() -> None:
    from app.dfi.domain.flow import record_decline
    from app.dfi.domain.request import Reviewer
    from tests.dfi.support import NOW, pending

    request = pending()
    reviewer = Reviewer(reviewer_ref="m-pl", role="pl")
    record_decline(request, reviewer=reviewer, expected_revision=1, now=NOW, reason="あ" * 500)
    with pytest.raises(FlowError):
        record_decline(request, reviewer=reviewer, expected_revision=1, now=NOW, reason="あ" * 501)


def test_a_requester_cannot_review_their_own_request_even_in_the_owning_role() -> None:
    world = World()
    pl = world.service(R.PL, "m-pl")
    request_id = pl.create(new_judgment()).request.request_id
    pl.submit(request_id)
    view = pl.get(request_id)
    assert (view.is_mine, view.can_review) == (True, False)
    with pytest.raises(FlowError) as caught:
        pl.record_agreement(request_id, 1)
    assert caught.value.code is ReasonCode.ACTOR_NOT_PERMITTED
