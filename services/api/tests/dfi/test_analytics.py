"""Process-level analysis: aggregate by kind of judgment, never by person, small cells hidden."""

from datetime import datetime, timedelta

import pytest

from app.dfi.application.access import AccessDeniedError
from app.dfi.domain.analytics import UNDECIDED_NOTICE, AnalyticsCell, AnalyticsReport, summarize
from app.dfi.domain.enums import EventType as E
from app.dfi.domain.enums import JudgmentStatus as S
from app.dfi.domain.flow import JudgmentEvent
from app.dfi.domain.governance import DfiRole
from app.dfi.domain.request import JudgmentRequest
from tests.dfi.fakes import World, new_judgment
from tests.dfi.support import DUE, NOW, pending

R = DfiRole
KIND = "verification_scope_change"


def request(n: int, status: S, kind: str = KIND, due: datetime = DUE) -> JudgmentRequest:
    return pending(kind).model_copy(
        update={"request_id": f"req-{kind}-{n}", "status": status, "due_at": due}
    )


def event(kind: E, minutes: int, actor: str = "x") -> JudgmentEvent:
    return JudgmentEvent(
        event_type=kind,
        old_status=S.PENDING_REVIEW,
        new_status=S.PENDING_REVIEW,
        actor_ref=actor,
        revision=1,
        policy_version="dfi-policy-v1",
        reason_code=None,
        occurred_at=NOW + timedelta(minutes=minutes),
    )


def cell(report: AnalyticsReport, kind: str = KIND) -> AnalyticsCell:
    return next(c for c in report.cells if c.decision_type == kind)


def many(counts: dict[S, int], kind: str = KIND) -> tuple[JudgmentRequest, ...]:
    rows: list[JudgmentRequest] = []
    n = 0
    for status, count in counts.items():
        for _ in range(count):
            n += 1
            rows.append(request(n, status, kind))
    return tuple(rows)


# ---- what is counted ----


def test_drafts_and_cancelled_drafts_are_not_judgments() -> None:
    rows = many({S.DRAFT: 3, S.CANCELLED: 2, S.PENDING_REVIEW: 1})
    report = summarize(rows, {}, now=NOW, min_cell=None)
    assert cell(report).submitted == 1


def test_the_parts_add_up_to_the_whole() -> None:
    rows = many(
        {S.PENDING_REVIEW: 2, S.NEEDS_INFORMATION: 1, S.AGREED_ON_RECORD: 2, S.WITHDRAWN: 1}
    )
    c = cell(summarize(rows, {}, now=NOW, min_cell=None))
    assert (c.submitted, c.open, c.recorded, c.withdrawn) == (6, 3, 2, 1)
    assert c.open is not None and c.recorded is not None and c.withdrawn is not None
    assert c.open + c.recorded + c.withdrawn == c.submitted


def test_overdue_is_counted_from_the_clock_only_among_open_requests() -> None:
    late = DUE + timedelta(days=1)
    rows = (
        request(1, S.PENDING_REVIEW),
        request(2, S.PENDING_REVIEW),
        request(3, S.AGREED_ON_RECORD),
    )
    assert cell(summarize(rows, {}, now=NOW, min_cell=None)).overdue == 0
    later = summarize(rows, {}, now=late, min_cell=None)
    assert cell(later).overdue == 2
    assert cell(later).recorded == 1


def test_escalated_counts_requests_that_ever_asked_for_the_next_owner() -> None:
    rows = (request(1, S.AGREED_ON_RECORD), request(2, S.PENDING_REVIEW))
    events = {rows[0].request_id: (event(E.ESCALATE, 5),), rows[1].request_id: ()}
    assert cell(summarize(rows, events, now=NOW, min_cell=None)).escalated == 1


def test_the_median_is_taken_from_submission_to_the_first_recorded_outcome() -> None:
    rows = (
        request(1, S.AGREED_ON_RECORD),
        request(2, S.DECLINED_ON_RECORD),
        request(3, S.AGREED_ON_RECORD),
    )
    events = {
        rows[0].request_id: (event(E.SUBMIT, 0), event(E.RECORD_AGREEMENT, 60)),
        rows[1].request_id: (event(E.SUBMIT, 0), event(E.RECORD_DECLINE, 60)),
        rows[2].request_id: (event(E.SUBMIT, 0), event(E.RECORD_AGREEMENT, 300)),
    }
    # the median is 1 hour; the mean would be about 2.33
    assert cell(summarize(rows, events, now=NOW, min_cell=None)).median_hours_to_record == 1.0


def test_no_median_without_a_recorded_outcome_or_a_submission() -> None:
    rows = (request(1, S.AGREED_ON_RECORD), request(2, S.PENDING_REVIEW))
    events = {rows[0].request_id: (event(E.RECORD_AGREEMENT, 60),)}
    assert cell(summarize(rows, events, now=NOW, min_cell=None)).median_hours_to_record is None


def test_each_kind_is_its_own_cell_in_a_stable_order() -> None:
    rows = many({S.PENDING_REVIEW: 1}, KIND) + many({S.PENDING_REVIEW: 1}, "priority_change")
    report = summarize(rows, {}, now=NOW, min_cell=None)
    assert [c.decision_type for c in report.cells] == sorted(c.decision_type for c in report.cells)
    assert len(report.cells) == 2


# ---- the threshold is a decision, not a default (DR-29) ----


def test_with_no_threshold_everything_is_shown_and_the_report_says_it_is_synthetic_only() -> None:
    report = summarize(many({S.PENDING_REVIEW: 1}), {}, now=NOW, min_cell=None)
    assert report.threshold_decided is False
    assert report.notice == UNDECIDED_NOTICE
    assert report.min_cell is None
    assert cell(report).suppressed is False and cell(report).submitted == 1


def test_with_a_threshold_the_notice_goes_away() -> None:
    report = summarize(many({S.PENDING_REVIEW: 5}), {}, now=NOW, min_cell=5)
    assert (report.threshold_decided, report.notice, report.min_cell) == (True, None, 5)


@pytest.mark.parametrize("bad", [0, 1, -3])
def test_a_threshold_that_hides_nobody_is_refused(bad: int) -> None:
    with pytest.raises(ValueError):
        summarize((), {}, now=NOW, min_cell=bad)


def test_a_cell_below_the_threshold_shows_nothing_but_its_kind() -> None:
    report = summarize(many({S.PENDING_REVIEW: 4}), {}, now=NOW, min_cell=5)
    c = cell(report)
    assert c.suppressed is True
    assert c.model_dump(exclude={"decision_type", "suppressed"}, exclude_none=True) == {}


def test_a_cell_at_the_threshold_is_shown() -> None:
    c = cell(summarize(many({S.PENDING_REVIEW: 5}), {}, now=NOW, min_cell=5))
    assert (c.suppressed, c.submitted, c.open) == (False, 5, 5)


def test_a_hidden_part_cannot_be_worked_out_because_the_whole_cell_is_hidden() -> None:
    # 6 submitted, 5 open, 1 withdrawn: the 1 is below the threshold, so showing the other numbers
    # would reveal it by subtraction.
    rows = many({S.PENDING_REVIEW: 5, S.WITHDRAWN: 1})
    c = cell(summarize(rows, {}, now=NOW, min_cell=5))
    assert c.suppressed is True
    assert c.submitted is None and c.open is None and c.withdrawn is None


def test_a_part_that_is_really_zero_is_shown_as_zero() -> None:
    c = cell(summarize(many({S.PENDING_REVIEW: 5}), {}, now=NOW, min_cell=5))
    assert (c.recorded, c.withdrawn) == (0, 0)


def test_a_small_sub_count_is_hidden_without_hiding_the_cell() -> None:
    late = DUE + timedelta(days=1)
    rows = many({S.PENDING_REVIEW: 5, S.AGREED_ON_RECORD: 5})
    rows = tuple(
        r.model_copy(update={"due_at": late + timedelta(days=9) if i != 0 else DUE})
        for i, r in enumerate(rows)
    )
    c = cell(summarize(rows, {}, now=late, min_cell=5))
    assert c.suppressed is False
    assert c.overdue is None  # exactly one overdue request: below the threshold, so not shown
    assert c.submitted == 10


def test_the_median_needs_enough_recorded_outcomes() -> None:
    rows = many({S.AGREED_ON_RECORD: 5, S.PENDING_REVIEW: 5})
    events = {
        r.request_id: (event(E.SUBMIT, 0), event(E.RECORD_AGREEMENT, 60))
        for r in rows
        if r.status is S.AGREED_ON_RECORD
    }
    assert cell(summarize(rows, events, now=NOW, min_cell=5)).median_hours_to_record == 1.0
    few = many({S.AGREED_ON_RECORD: 4, S.PENDING_REVIEW: 5})
    events = {r.request_id: (event(E.SUBMIT, 0), event(E.RECORD_AGREEMENT, 60)) for r in few}
    c = cell(summarize(few, events, now=NOW, min_cell=5))
    assert c.suppressed is True


def test_no_overall_total_is_published_so_one_hidden_cell_cannot_be_subtracted() -> None:
    assert "total" not in " ".join(summarize((), {}, now=NOW, min_cell=None).model_dump())


# ---- nobody is the subject ----


def test_the_report_has_no_person_role_or_reviewer_field() -> None:
    fields = set(AnalyticsCell.model_fields)
    assert not {"actor", "actor_ref", "reviewer", "requester", "role", "person", "user"} & fields
    report = summarize(many({S.AGREED_ON_RECORD: 2}), {}, now=NOW, min_cell=None)
    dumped = report.model_dump_json()
    assert "demo-" not in dumped and "m-requester" not in dumped


def test_who_acted_does_not_change_the_numbers() -> None:
    rows = (request(1, S.AGREED_ON_RECORD),)
    a = {rows[0].request_id: (event(E.SUBMIT, 0, "alice"), event(E.RECORD_AGREEMENT, 30, "alice"))}
    b = {rows[0].request_id: (event(E.SUBMIT, 0, "bob"), event(E.RECORD_AGREEMENT, 30, "bob"))}
    assert summarize(rows, a, now=NOW, min_cell=None) == summarize(rows, b, now=NOW, min_cell=None)


# ---- through the service ----


def seeded(world: World, n: int = 3) -> None:
    for i in range(n):
        maker = world.service(R.MEMBER, f"m-r{i}")
        created = maker.create(new_judgment())
        maker.submit(created.request.request_id)
        world.service(R.PL, "m-pl").record_agreement(created.request.request_id, 1)


def test_only_a_pl_or_a_sponsor_may_read_the_analysis() -> None:
    world = World()
    seeded(world)
    assert world.service(R.PL, "m-pl").analytics().cells
    assert world.service(R.SPONSOR, "m-sp").analytics().cells
    for role in (R.MEMBER, R.PEER_REVIEWER, R.ADMIN):
        with pytest.raises(AccessDeniedError):
            world.service(role, f"x-{role.value}").analytics()
    assert world.audit.rows[-1].outcome.value == "denied"


def test_the_analysis_counts_every_request_whoever_asks_but_names_nobody() -> None:
    world = World()
    seeded(world, 3)
    report = world.service(R.PL, "m-pl").analytics()
    c = cell(report)
    assert (c.submitted, c.recorded) == (3, 3)
    assert "m-r0" not in report.model_dump_json() and "m-pl" not in report.model_dump_json()


def test_reading_the_analysis_writes_nothing() -> None:
    world = World()
    seeded(world, 2)
    before = (dict(world.requests.rows), list(world.events.rows))
    world.service(R.PL, "m-pl").analytics()
    assert (dict(world.requests.rows), list(world.events.rows)) == before


def test_an_outcome_dated_before_the_submission_gives_no_time() -> None:
    rows = (request(1, S.AGREED_ON_RECORD),)
    events = {rows[0].request_id: (event(E.SUBMIT, 60), event(E.RECORD_AGREEMENT, 0))}
    assert cell(summarize(rows, events, now=NOW, min_cell=None)).median_hours_to_record is None


def test_a_small_escalation_count_is_hidden_without_hiding_the_cell() -> None:
    rows = many({S.AGREED_ON_RECORD: 5, S.PENDING_REVIEW: 5})
    events = {rows[0].request_id: (event(E.ESCALATE, 5),)}
    c = cell(summarize(rows, events, now=NOW, min_cell=5))
    assert c.suppressed is False and c.escalated is None
    assert cell(summarize(rows, events, now=NOW, min_cell=None)).escalated == 1


def test_the_median_needs_enough_outcomes_that_have_a_time() -> None:
    rows = many({S.AGREED_ON_RECORD: 5, S.PENDING_REVIEW: 5})
    events = {
        r.request_id: (event(E.SUBMIT, 0), event(E.RECORD_AGREEMENT, 60))
        for r in rows[:2]  # only two of the five recorded outcomes have a time
    }
    c = cell(summarize(rows, events, now=NOW, min_cell=5))
    assert c.recorded == 5 and c.median_hours_to_record is None


# ---- sent back, period and where to look (UI-23) ----


def test_returned_counts_requests_that_were_ever_asked_for_more_information() -> None:
    rows = (request(1, S.PENDING_REVIEW), request(2, S.PENDING_REVIEW), request(3, S.WITHDRAWN))
    events = {
        rows[0].request_id: (event(E.SUBMIT, 0), event(E.REQUEST_INFORMATION, 5)),
        rows[1].request_id: (event(E.SUBMIT, 0),),
        rows[2].request_id: (
            event(E.SUBMIT, 0),
            event(E.REQUEST_INFORMATION, 5),
            event(E.REQUEST_INFORMATION, 9),
        ),
    }
    assert cell(summarize(rows, events, now=NOW, min_cell=None)).returned == 2


def test_the_period_runs_from_the_first_to_the_last_day_a_counted_request_was_submitted() -> None:
    rows = (request(1, S.PENDING_REVIEW), request(2, S.AGREED_ON_RECORD), request(3, S.DRAFT))
    day = 24 * 60
    events = {
        rows[0].request_id: (event(E.SUBMIT, 3 * day), event(E.RESUBMIT, 9 * day)),
        rows[1].request_id: (event(E.SUBMIT, 1 * day),),
        rows[2].request_id: (event(E.SUBMIT, 20 * day),),  # a draft is not counted
    }
    report = summarize(rows, events, now=NOW, min_cell=None)
    assert report.period_start == (NOW + timedelta(days=1)).date()
    assert report.period_end == (NOW + timedelta(days=3)).date()
    empty = summarize((), {}, now=NOW, min_cell=None)
    assert (empty.period_start, empty.period_end) == (None, None)


def test_where_to_look_comes_only_from_numbers_that_are_shown() -> None:
    rows = (
        request(1, S.PENDING_REVIEW, due=NOW - timedelta(hours=1)),
        request(2, S.PENDING_REVIEW),
        *(request(n, S.AGREED_ON_RECORD) for n in range(3, 7)),
    )
    events = {rows[0].request_id: (event(E.SUBMIT, 0), event(E.REQUEST_INFORMATION, 5))}
    shown = cell(summarize(rows, events, now=NOW, min_cell=None))
    assert shown.attention == ("overdue", "returned")
    # with a threshold of 2 the single overdue and the single returned request are hidden,
    # so they must not come back as hints either
    hidden = cell(summarize(rows, events, now=NOW, min_cell=2))
    assert hidden.suppressed is False and hidden.open == 2
    assert (hidden.overdue, hidden.returned) == (None, None)
    assert hidden.attention == ()


def test_escalation_is_a_place_to_look_too() -> None:
    rows = (request(1, S.ESCALATION_REQUESTED),)
    events = {rows[0].request_id: (event(E.SUBMIT, 0), event(E.ESCALATE, 5))}
    assert cell(summarize(rows, events, now=NOW, min_cell=None)).attention == ("escalated",)


def test_a_request_counts_on_the_day_it_was_first_submitted() -> None:
    rows = (request(1, S.PENDING_REVIEW),)
    day = 24 * 60
    events = {rows[0].request_id: (event(E.SUBMIT, 6 * day), event(E.SUBMIT, 2 * day))}
    report = summarize(rows, events, now=NOW, min_cell=None)
    first = (NOW + timedelta(days=2)).date()
    assert (report.period_start, report.period_end) == (first, first)
