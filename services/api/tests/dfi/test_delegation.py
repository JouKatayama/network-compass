"""Delegation: only a recorded, live, bounded delegation lets someone review in another's place."""

from datetime import timedelta

import pytest
from pydantic import ValidationError

from app.dfi.domain.delegation import Delegation, delegation_applies
from app.dfi.domain.enums import JudgmentLevel as L
from app.dfi.domain.enums import JudgmentStatus as S
from app.dfi.domain.enums import ReasonCode
from app.dfi.domain.fixtures import SYNTHETIC_DELEGATIONS_V1
from app.dfi.domain.flow import FlowError, record_agreement, usable_delegation
from app.dfi.domain.governance import DfiRole
from app.dfi.domain.request import Reviewer
from tests.dfi.fakes import World, new_judgment
from tests.dfi.support import NOW, REQUESTER, pending

R = DfiRole
PROJECT = "project-demo-a"


def delegation(**changes: object) -> Delegation:
    base: dict[str, object] = {
        "delegation_id": "del-t-1",
        "delegator_role": "pl",
        "delegate_ref": "m-deputy",
        "project_ref": PROJECT,
        "max_level": L.L3,
        "valid_from": NOW - timedelta(days=1),
        "valid_until": NOW + timedelta(days=30),
        "basis": "PL 不在期間の代理（合成）",
    }
    return Delegation.model_validate({**base, **changes})


def applies(d: Delegation, **changes: object) -> bool:
    args: dict[str, object] = {
        "reviewer_ref": "m-deputy",
        "requester_ref": REQUESTER,
        "project_ref": PROJECT,
        "level": L.L3,
        "owning_roles": frozenset({"pl"}),
        "now": NOW,
    }
    return delegation_applies(d, **{**args, **changes})  # type: ignore[arg-type]


# ---- the rule (AT-DFI-06 / 07) ----


def test_a_live_recorded_delegation_applies() -> None:
    assert applies(delegation())


@pytest.mark.parametrize(
    "change",
    [
        {"reviewer_ref": "m-colleague"},
        {"project_ref": "project-demo-b"},
        {"owning_roles": frozenset({"sponsor"})},
        {"owning_roles": frozenset()},
        {"level": None},
        {"level": L.L4},
        {"requester_ref": "m-deputy"},
        {"now": NOW - timedelta(days=2)},
        {"now": NOW + timedelta(days=31)},
    ],
)
def test_any_one_missing_condition_means_no(change: dict[str, object]) -> None:
    assert not applies(delegation(), **change)


def test_a_revoked_delegation_applies_to_nobody() -> None:
    assert not applies(delegation(revoked=True))


def test_the_window_includes_its_start_and_excludes_its_end() -> None:
    d = delegation()
    assert applies(d, now=d.valid_from)
    assert not applies(d, now=d.valid_until)


def test_a_delegation_cannot_cover_more_than_its_level() -> None:
    assert applies(delegation(max_level=L.L3), level=L.L2)
    assert applies(delegation(max_level=L.L2), level=L.L2)
    assert not applies(delegation(max_level=L.L2), level=L.L3)
    assert not applies(delegation(max_level=L.L1), level=L.L2)


def test_a_delegation_can_never_reach_the_formal_route() -> None:
    with pytest.raises(ValidationError):
        delegation(max_level=L.L4)


def test_a_delegation_must_end_after_it_starts() -> None:
    with pytest.raises(ValidationError):
        delegation(valid_until=NOW - timedelta(days=5))


# ---- in the flow ----


def reviewer(d: Delegation | None, ref: str = "m-deputy", role: str = "peer_reviewer") -> Reviewer:
    return Reviewer(reviewer_ref=ref, role=role, delegation=d)


def test_a_delegate_can_record_and_the_event_names_the_delegation_only() -> None:
    moved = record_agreement(
        pending(), reviewer=reviewer(delegation()), expected_revision=1, now=NOW
    )
    assert moved.request.status is S.AGREED_ON_RECORD
    assert moved.event.actor_ref == "m-deputy"
    assert moved.event.delegation_id == "del-t-1"
    assert "不在" not in moved.event.model_dump_json()


def test_the_owner_acting_for_themselves_leaves_no_delegation_mark() -> None:
    owner = Reviewer(reviewer_ref="m-pl", role="pl", delegation=delegation())
    moved = record_agreement(pending(), reviewer=owner, expected_revision=1, now=NOW)
    assert moved.event.delegation_id is None


@pytest.mark.parametrize(
    "bad",
    [
        delegation(revoked=True),
        delegation(valid_until=NOW - timedelta(seconds=1)),
        delegation(valid_from=NOW + timedelta(seconds=1)),
        delegation(project_ref="project-demo-b"),
        delegation(delegator_role="sponsor"),
        delegation(delegate_ref="m-somebody-else"),
        delegation(max_level=L.L2),
    ],
)
def test_a_delegation_that_does_not_apply_gives_no_rights(bad: Delegation) -> None:
    with pytest.raises(FlowError) as caught:
        record_agreement(pending(), reviewer=reviewer(bad), expected_revision=1, now=NOW)
    assert caught.value.code is ReasonCode.ACTOR_NOT_PERMITTED


def test_seniority_or_being_a_colleague_gives_no_rights_without_a_record() -> None:
    for role in ("sponsor", "peer_reviewer", "pl_manager"):
        with pytest.raises(FlowError):
            record_agreement(
                pending(), reviewer=reviewer(None, role=role), expected_revision=1, now=NOW
            )


def test_a_delegate_cannot_review_their_own_request() -> None:
    own = pending().model_copy(update={"requester_ref": "m-deputy"})
    with pytest.raises(FlowError):
        record_agreement(own, reviewer=reviewer(delegation()), expected_revision=1, now=NOW)


def test_a_delegation_does_not_open_the_formal_route() -> None:
    gated = pending("internal_doc_structure", risk_flags=())  # L1, owner = requester role
    assert usable_delegation(gated, (delegation(),), "m-deputy", NOW) is None


def test_usable_delegation_picks_only_one_that_applies_now() -> None:
    ok, expired = (
        delegation(),
        delegation(
            delegation_id="del-t-2",
            valid_until=NOW - timedelta(days=1),
            valid_from=NOW - timedelta(days=9),
        ),
    )
    request = pending()
    assert usable_delegation(request, (expired, ok), "m-deputy", NOW) == ok
    assert usable_delegation(request, (expired,), "m-deputy", NOW) is None
    assert usable_delegation(request, (ok,), "m-other", NOW) is None


# ---- through the service ----


def world_with(*delegations: Delegation) -> World:
    world = World()
    world.delegations = delegations
    return world


def submitted(world: World) -> str:
    maker = world.service(R.MEMBER, "m-requester")
    created = maker.create(new_judgment())
    maker.submit(created.request.request_id)
    return created.request.request_id


def test_a_delegate_sees_the_request_and_can_review_it() -> None:
    world = world_with(delegation())
    request_id = submitted(world)
    deputy = world.service(R.PEER_REVIEWER, "m-deputy")
    view = deputy.get(request_id)
    assert (view.can_review, view.via_delegation) == (True, "del-t-1")
    assert [v.request.request_id for v in deputy.inbox()] == [request_id]
    done = deputy.record_agreement(request_id, 1)
    assert done.request.status is S.AGREED_ON_RECORD
    history = world.service(R.MEMBER, "m-requester").history(request_id)
    assert history[-1].delegation_id == "del-t-1"


def test_without_a_delegation_the_same_person_sees_nothing() -> None:
    world = world_with()
    request_id = submitted(world)
    from app.dfi.application.service import UnknownRequestError

    with pytest.raises(UnknownRequestError):
        world.service(R.PEER_REVIEWER, "m-deputy").get(request_id)


def test_the_owner_role_still_reviews_normally_and_is_not_marked_as_delegate() -> None:
    world = world_with(delegation())
    request_id = submitted(world)
    pl_view = world.service(R.PL, "m-pl").get(request_id)
    assert (pl_view.can_review, pl_view.via_delegation) == (True, None)


def test_a_role_that_may_not_review_at_all_cannot_use_a_delegation() -> None:
    world = world_with(delegation(delegate_ref="m-member-deputy"))
    request_id = submitted(world)
    from app.dfi.application.access import AccessDeniedError
    from app.dfi.application.service import UnknownRequestError

    member = world.service(R.MEMBER, "m-member-deputy")
    with pytest.raises(UnknownRequestError):
        member.get(request_id)
    with pytest.raises(AccessDeniedError):
        member.record_agreement(request_id, 1)


def test_revoking_or_expiring_takes_effect_on_the_next_look() -> None:
    from app.dfi.application.service import UnknownRequestError

    world = world_with(delegation())
    request_id = submitted(world)
    deputy = world.service(R.PEER_REVIEWER, "m-deputy")
    assert deputy.get(request_id).can_review
    world.delegations = (delegation(revoked=True),)
    with pytest.raises(UnknownRequestError):
        world.service(R.PEER_REVIEWER, "m-deputy").get(request_id)
    world.delegations = (delegation(valid_until=NOW + timedelta(days=1)),)
    world.now = NOW + timedelta(days=2)
    with pytest.raises(UnknownRequestError):
        world.service(R.PEER_REVIEWER, "m-deputy").get(request_id)


def test_a_delegation_for_another_project_gives_no_sight_of_the_request() -> None:
    from app.dfi.application.service import UnknownRequestError

    world = world_with(delegation(project_ref="project-demo-b"))
    request_id = submitted(world)
    with pytest.raises(UnknownRequestError):
        world.service(R.PEER_REVIEWER, "m-deputy").get(request_id)


def test_a_delegation_never_reaches_a_formal_route_request() -> None:
    from app.dfi.application.service import UnknownRequestError
    from app.dfi.domain.enums import RiskFlag

    world = world_with(delegation())
    maker = world.service(R.MEMBER, "m-requester")
    created = maker.create(new_judgment(risk_flags=(RiskFlag.CONTRACT,)))
    maker.submit(created.request.request_id)
    with pytest.raises(UnknownRequestError):
        world.service(R.PEER_REVIEWER, "m-deputy").get(created.request.request_id)


def test_a_delegate_still_cannot_decide_a_request_of_a_different_owner_role() -> None:
    from app.dfi.application.service import UnknownRequestError

    world = world_with(delegation(delegator_role="sponsor"))
    request_id = submitted(world)
    with pytest.raises(UnknownRequestError):
        world.service(R.PEER_REVIEWER, "m-deputy").get(request_id)


def test_the_audit_and_history_never_carry_the_delegations_basis() -> None:
    world = world_with(delegation())
    request_id = submitted(world)
    world.service(R.PEER_REVIEWER, "m-deputy").record_agreement(request_id, 1)
    history = " ".join(
        e.model_dump_json() for e in world.service(R.MEMBER, "m-requester").history(request_id)
    )
    audit = " ".join(e.model_dump_json() for e in world.audit.rows)
    assert "不在期間" not in history and "不在期間" not in audit


def test_the_demo_ledger_has_exactly_one_bounded_delegation() -> None:
    [d] = SYNTHETIC_DELEGATIONS_V1
    assert (d.delegator_role, d.max_level, d.revoked) == ("pl", L.L3, False)
    assert d.valid_until > d.valid_from


def test_asking_for_information_under_a_delegation_is_marked_too() -> None:
    from app.dfi.domain.flow import request_information

    moved = request_information(
        pending(), reviewer=reviewer(delegation()), reason="利用条件を教えて", now=NOW
    )
    assert moved.event.delegation_id == "del-t-1"
    assert "利用条件" not in moved.event.model_dump_json()


def test_someone_who_is_both_owner_and_listed_delegate_is_not_shown_as_a_delegate() -> None:
    world = world_with(delegation(delegate_ref="m-pl"))
    request_id = submitted(world)
    view = world.service(R.PL, "m-pl").get(request_id)
    assert (view.can_review, view.via_delegation) == (True, None)
    done = world.service(R.PL, "m-pl").record_agreement(request_id, 1)
    assert done.request.status is S.AGREED_ON_RECORD
    event = world.service(R.MEMBER, "m-requester").history(request_id)[-1]
    assert event.delegation_id is None


def test_a_delegate_sees_but_cannot_record_while_the_requester_must_answer() -> None:
    world = world_with(delegation())
    request_id = submitted(world)
    world.service(R.PL, "m-pl").request_information(request_id, "根拠を足してください")
    view = world.service(R.PEER_REVIEWER, "m-deputy").get(request_id)
    assert view.request.status is S.NEEDS_INFORMATION
    assert view.can_review is False
    with pytest.raises(FlowError):
        world.service(R.PEER_REVIEWER, "m-deputy").record_agreement(request_id, 1)
