"""Decision Brief options and sources: who sees which one, and what nobody sees."""

import pytest
from pydantic import ValidationError

from app.dfi.application.service import UnknownRequestError
from app.dfi.domain.fixtures import SYNTHETIC_SOURCES_V1
from app.dfi.domain.governance import DfiRole
from app.dfi.domain.request import RevisionContent
from app.dfi.domain.sources import SourceNotAvailableError
from tests.dfi.fakes import World, new_judgment
from tests.dfi.support import DUE

R = DfiRole
PROCEDURE = "src-demo-procedure"
RISK_MEMO = "src-demo-risk-memo"
SPONSOR_NOTE = "src-demo-sponsor-note"
TITLES = ("検証手順書", "リスク整理メモ", "スポンサー向け方針メモ")


def pl_request(
    world: World, sources: tuple[str, ...], decision_type: str = "peer_design_review"
) -> str:
    """A PL asks a peer to review; the peer's own rights decide what the peer sees."""
    pl = world.service(R.PL, "m-pl")
    created = pl.create(
        new_judgment(decision_type, source_refs=sources, options=("案A: 追加する", "案B: 見送る"))
    )
    pl.submit(created.request.request_id)
    return created.request.request_id


def dump(view: object) -> str:
    return str(view.model_dump_json())  # type: ignore[attr-defined]


# ---- options ----


def test_options_are_kept_and_shown_with_the_request() -> None:
    world = World()
    request_id = pl_request(world, ())
    view = world.service(R.PEER_REVIEWER, "m-peer").get(request_id)
    assert view.request.options == ("案A: 追加する", "案B: 見送る")
    assert view.sources == ()


def test_options_are_limited_distinct_and_free_of_blank_entries() -> None:
    with pytest.raises(ValidationError):
        new_judgment(options=tuple(f"案{i}" for i in range(6)))
    with pytest.raises(ValidationError):
        new_judgment(options=("案A", "案A"))
    with pytest.raises(ValidationError):
        new_judgment(options=("  ",))
    with pytest.raises(ValidationError):
        new_judgment(source_refs=("src-demo-procedure", "src-demo-procedure"))


# ---- attaching ----


def test_a_requester_can_attach_only_what_they_can_read() -> None:
    world = World()
    member = world.service(R.MEMBER, "m-requester")
    ok = member.create(new_judgment(source_refs=(PROCEDURE,)))
    assert [s.title for s in ok.sources] == ["検証手順書（合成）"]
    for blocked in (RISK_MEMO, SPONSOR_NOTE):
        with pytest.raises(SourceNotAvailableError):
            member.create(new_judgment(source_refs=(blocked,)))
    assert len(world.requests.rows) == 1


def test_not_yours_and_no_such_source_get_exactly_the_same_answer() -> None:
    world = World()
    member = world.service(R.MEMBER, "m-requester")
    answers = []
    for ref in (RISK_MEMO, "src-does-not-exist"):
        with pytest.raises(SourceNotAvailableError) as caught:
            member.create(new_judgment(source_refs=(ref,)))
        answers.append((type(caught.value), str(caught.value), caught.value.args))
    assert answers[0] == answers[1]
    assert RISK_MEMO not in answers[0][1]


def test_one_unreadable_source_refuses_the_whole_request() -> None:
    world = World()
    member = world.service(R.MEMBER, "m-requester")
    with pytest.raises(SourceNotAvailableError):
        member.create(new_judgment(source_refs=(PROCEDURE, RISK_MEMO)))
    assert world.requests.rows == {}


def test_the_list_of_attachable_sources_is_only_what_the_role_can_read() -> None:
    world = World()
    names = {
        role: {s.source_id for s in world.service(role, f"x-{role.value}").readable_sources()}
        for role in (R.MEMBER, R.PL, R.SPONSOR)
    }
    assert names[R.MEMBER] == {PROCEDURE}
    assert names[R.PL] == {PROCEDURE, RISK_MEMO}
    assert names[R.SPONSOR] == {PROCEDURE, RISK_MEMO, SPONSOR_NOTE}


# ---- who sees what (AT-DFI-09) ----


def test_a_reader_without_access_sees_no_title_no_id_and_no_count() -> None:
    world = World()
    request_id = pl_request(world, (PROCEDURE, RISK_MEMO))
    peer = world.service(R.PEER_REVIEWER, "m-peer").get(request_id)
    assert [s.source_id for s in peer.sources] == [PROCEDURE]
    assert peer.request.source_refs == (PROCEDURE,)
    text = dump(peer)
    assert RISK_MEMO not in text
    assert "リスク整理メモ" not in text
    mine = world.service(R.PL, "m-pl").get(request_id)
    assert [s.source_id for s in mine.sources] == [PROCEDURE, RISK_MEMO]


def test_a_request_with_only_unreadable_sources_looks_like_one_with_none() -> None:
    world = World()
    with_hidden = pl_request(world, (RISK_MEMO,))
    without = pl_request(world, ())
    peer = world.service(R.PEER_REVIEWER, "m-peer")
    a, b = peer.get(with_hidden), peer.get(without)
    assert (a.sources, a.request.source_refs) == (b.sources, b.request.source_refs) == ((), ())


def test_the_inbox_also_hides_what_the_reader_may_not_read() -> None:
    world = World()
    pl_request(world, (PROCEDURE, RISK_MEMO))
    [item] = world.service(R.PEER_REVIEWER, "m-peer").inbox()
    assert [s.source_id for s in item.sources] == [PROCEDURE]
    assert RISK_MEMO not in dump(item)


def test_a_reviewers_decision_keeps_every_attached_source_in_the_store() -> None:
    world = World()
    request_id = pl_request(world, (PROCEDURE, RISK_MEMO))
    world.service(R.PEER_REVIEWER, "m-peer").record_agreement(request_id, 1)
    assert world.requests.rows[request_id].source_refs == (PROCEDURE, RISK_MEMO)
    assert [s.source_id for s in world.service(R.PL, "m-pl").get(request_id).sources] == [
        PROCEDURE,
        RISK_MEMO,
    ]


# ---- revocation (AT-DFI-23) ----


def test_revoking_a_source_removes_it_from_every_screen_at_once() -> None:
    world = World()
    request_id = pl_request(world, (PROCEDURE, RISK_MEMO))
    before = world.service(R.PL, "m-pl").get(request_id)
    assert len(before.sources) == 2
    world.catalog = SYNTHETIC_SOURCES_V1.revoke(RISK_MEMO)
    after = world.service(R.PL, "m-pl").get(request_id)
    assert [s.source_id for s in after.sources] == [PROCEDURE]
    assert "リスク整理メモ" not in dump(after)
    assert RISK_MEMO not in dump(after)
    assert RISK_MEMO not in world.service(R.PL, "m-pl").inbox()[0].model_dump_json()


def test_removing_one_reader_hides_it_from_that_role_only() -> None:
    world = World()
    request_id = pl_request(world, (PROCEDURE,))
    world.catalog = SYNTHETIC_SOURCES_V1.without_reader(PROCEDURE, "peer_reviewer")
    assert world.service(R.PEER_REVIEWER, "m-peer").get(request_id).sources == ()
    assert len(world.service(R.PL, "m-pl").get(request_id).sources) == 1


def test_history_and_audit_never_carry_a_source_title_or_id() -> None:
    world = World()
    request_id = pl_request(world, (PROCEDURE, RISK_MEMO))
    world.service(R.PEER_REVIEWER, "m-peer").record_agreement(request_id, 1)
    world.catalog = SYNTHETIC_SOURCES_V1.revoke(PROCEDURE)
    history = " ".join(e.model_dump_json() for e in world.service(R.PL, "m-pl").history(request_id))
    audit = " ".join(e.model_dump_json() for e in world.audit.rows)
    for text in (history, audit):
        assert PROCEDURE not in text and RISK_MEMO not in text
        assert not any(t in text for t in TITLES)


# ---- answering a request for information ----


def test_a_resubmission_can_change_options_and_sources_and_is_checked_again() -> None:
    world = World()
    pl = world.service(R.PL, "m-pl")
    request_id = pl_request(world, (PROCEDURE,))
    world.service(R.PEER_REVIEWER, "m-peer").request_information(request_id, "根拠を足してください")
    content = RevisionContent(
        question="根拠を足しました",
        decision_type="peer_design_review",
        options=("案A: 追加する",),
        source_refs=(PROCEDURE, RISK_MEMO),
        due_at=DUE,
    )
    answered = pl.resubmit(request_id, content)
    assert answered.request.revision == 2
    assert answered.request.options == ("案A: 追加する",)
    assert [s.source_id for s in answered.sources] == [PROCEDURE, RISK_MEMO]

    world.service(R.PEER_REVIEWER, "m-peer").request_information(request_id, "もう一度")
    bad = content.model_copy(update={"source_refs": (SPONSOR_NOTE,)})
    with pytest.raises(SourceNotAvailableError):
        pl.resubmit(request_id, bad)
    assert world.requests.rows[request_id].source_refs == (PROCEDURE, RISK_MEMO)


def test_a_stranger_still_cannot_reach_the_request_to_see_its_sources() -> None:
    world = World()
    request_id = pl_request(world, (PROCEDURE,))
    with pytest.raises(UnknownRequestError):
        world.service(R.SPONSOR, "m-sponsor").get(request_id)
