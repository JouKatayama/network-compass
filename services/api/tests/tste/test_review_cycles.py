"""ADR-024: review cycles stored and read, support tied to time slots, and the person's revocation.

Synthetic data only. The reference week is SYN-2027-W03 (v10 appendix C).
"""

import json
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.infrastructure.database import Base
from app.infrastructure.persistence.tste_person import SqlAlchemyTstePersonStore
from app.main import create_app
from app.settings import ApiEnvironment, ApiSettings
from app.tste.domain.enums import AcceptanceStatus
from app.tste.domain.governance import TsteRole
from app.tste.domain.models import SupportRequest
from app.tste.domain.personal import (
    RequestState,
    StaleWriteError,
    StoredSupportRequest,
    SupportSlot,
)
from app.tste.domain.review_cycle import (
    ReviewCycleInput,
    next_version,
    support_slots,
    view_cycle,
)
from app.tste.domain.review_week import Readiness
from tests.tste.test_decisions import BASE, role
from tests.tste.test_personal import AI_OFFER, DS, member

NOW = datetime(2027, 1, 18, 0, 0, tzinfo=UTC)
JST = "+09:00"


def at(day: int, hour: int) -> str:
    return f"2027-01-{day:02d}T{hour:02d}:00:00{JST}"


def cycle_body(**changes: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "cycleId": "SYN-2027-W03",
        "asOf": at(18, 9),
        "decisionBy": at(19, 12),
        "items": [
            {
                "itemId": "A-DESIGN",
                "due": at(20, 17),
                "parts": [
                    {"partId": "A-P", "role": "prepare", "minutes": 120, "latest": at(19, 15)},
                    {
                        "partId": "A-R",
                        "role": "review",
                        "minutes": 240,
                        "requires": ["A-P"],
                        "independent": True,
                    },
                ],
            },
            {
                "itemId": "B-MIGRATE",
                "due": at(22, 17),
                "parts": [{"partId": "B-R", "role": "review", "minutes": 240}],
            },
        ],
        "slots": [
            {
                "slotId": "W",
                "resource": "shared-01",
                "start": at(20, 9),
                "minutes": 240,
                "parts": ["A-R"],
            },
            {
                "slotId": "T",
                "resource": "shared-01",
                "start": at(21, 9),
                "minutes": 240,
                "parts": ["B-R"],
            },
        ],
    }
    body.update(changes)
    return body


def cycle_input(**changes: Any) -> ReviewCycleInput:
    return ReviewCycleInput.model_validate(cycle_body(**changes))


def stored(
    request_id: str = "req-1",
    *,
    offer_id: str = AI_OFFER,
    status: AcceptanceStatus = AcceptanceStatus.ACCEPTED,
    start: str = at(19, 13),
    minutes: int = 120,
    part_id: str = "A-P",
    **changes: Any,
) -> StoredSupportRequest:
    return StoredSupportRequest(
        request=SupportRequest(
            request_id=request_id,
            offer_id=offer_id,
            role_id="role-ai-design",
            hours_per_week=2,
            acceptance_status=status,
        ),
        dataset_id=DS,
        requested_by_role=TsteRole.PL,
        created_at=NOW - timedelta(days=1),
        slot=SupportSlot(
            cycle_id="SYN-2027-W03",
            part_id=part_id,
            start=datetime.fromisoformat(start),
            minutes=minutes,
        ),
        **changes,
    )


FIRST = next_version(None, cycle_input(), dataset_id=DS, role=TsteRole.PL, now=NOW)
EXPERTS = {AI_OFFER: "p-a", "offer-a-second": "p-a", "offer-b": "p-b"}


def view_with(*requests: StoredSupportRequest) -> Any:
    support = support_slots(FIRST, requests, EXPERTS, NOW)
    return view_cycle(FIRST, (FIRST,), support)


def item(view: Any, item_id: str) -> Any:
    return next(i for i in view.items if i.item_id == item_id)


# ---- versions: the original due date never moves (M01) ---------------------------------------


def test_the_reference_week_keeps_a_two_hour_gap_in_a() -> None:
    view = view_with()
    a, b = item(view, "A-DESIGN"), item(view, "B-MIGRATE")
    assert (a.gap_min, b.gap_min) == (120, 0)
    assert (a.readiness, b.readiness) == (Readiness.SHORT, Readiness.COVERED)
    assert (view.totals.registered, view.totals.covered, view.totals.short) == (2, 1, 1)
    assert view.environment == "synthetic"


def test_a_new_version_needs_the_version_it_was_based_on() -> None:
    with pytest.raises(StaleWriteError):
        next_version(FIRST, cycle_input(), dataset_id=DS, role=TsteRole.PL, now=NOW)
    with pytest.raises(StaleWriteError):
        next_version(
            FIRST, cycle_input(expectedRevision=2), dataset_id=DS, role=TsteRole.PL, now=NOW
        )
    second = next_version(
        FIRST,
        cycle_input(expectedRevision=1, adjustment="correction"),
        dataset_id=DS,
        role=TsteRole.PL,
        now=NOW,
    )
    assert second.scope.version == 2


def test_the_original_due_date_cannot_change_but_a_revised_one_can_be_set() -> None:
    moved = cycle_body(expectedRevision=1)
    moved["items"][1]["due"] = at(22, 18)
    with pytest.raises(ValueError, match="original due date of B-MIGRATE"):
        next_version(
            FIRST,
            ReviewCycleInput.model_validate(moved),
            dataset_id=DS,
            role=TsteRole.PL,
            now=NOW,
        )
    revised = cycle_body(expectedRevision=1, adjustment="revised_due")
    revised["items"][1]["revisedDue"] = at(22, 18)
    second = next_version(
        FIRST,
        ReviewCycleInput.model_validate(revised),
        dataset_id=DS,
        role=TsteRole.PL,
        now=NOW,
    )
    b = next(i for i in second.scope.items if i.item_id == "B-MIGRATE")
    assert b.due == datetime.fromisoformat(at(22, 17))
    assert b.revised_due == datetime.fromisoformat(at(22, 18))


def test_a_deliverable_is_never_dropped_and_a_late_one_says_so() -> None:
    dropped = cycle_body(expectedRevision=1)
    dropped["items"] = dropped["items"][:1]
    with pytest.raises(ValueError, match="cannot be dropped"):
        next_version(
            FIRST,
            ReviewCycleInput.model_validate(dropped),
            dataset_id=DS,
            role=TsteRole.PL,
            now=NOW,
        )
    added = cycle_body(expectedRevision=1, adjustment="late_add")
    added["items"].append(
        {
            "itemId": "C-NEW",
            "due": at(22, 17),
            "parts": [{"partId": "C-R", "role": "review", "minutes": 60}],
        }
    )
    with pytest.raises(ValueError, match="use late_add"):
        next_version(
            FIRST,
            ReviewCycleInput.model_validate(added),
            dataset_id=DS,
            role=TsteRole.PL,
            now=NOW,
        )
    added["items"][-1]["registration"] = "late_add"
    second = next_version(
        FIRST,
        ReviewCycleInput.model_validate(added),
        dataset_id=DS,
        role=TsteRole.PL,
        now=NOW,
    )
    assert len(second.scope.items) == 3


def test_support_resource_keys_cannot_be_typed_in() -> None:
    body = cycle_body()
    body["slots"][0]["resource"] = "support:p-a"
    with pytest.raises(ValueError, match="reserved"):
        ReviewCycleInput.model_validate(body)


# ---- support tied to a slot counts only when it really can (M06, v10 §4.1) -----------------


@pytest.mark.parametrize(
    ("changes", "status", "counted"),
    [
        ({}, AcceptanceStatus.PENDING, False),  # not answered
        ({}, AcceptanceStatus.ACCEPTED, False),  # accepted, the time not confirmed
        ({"slot_confirmed_at": NOW}, AcceptanceStatus.ACCEPTED, True),
    ],
)
def test_support_counts_only_once_accepted_and_confirmed(
    changes: dict[str, Any], status: AcceptanceStatus, counted: bool
) -> None:
    view = view_with(stored(status=status, **changes))
    a = item(view, "A-DESIGN")
    assert a.gap_min == (0 if counted else 120)
    assert a.gap_if_confirmed_min == 0
    assert a.readiness is (Readiness.COVERED if counted else Readiness.UNKNOWN)
    assert (view.support_confirmed_min, view.support_unconfirmed_min) == (
        (120, 0) if counted else (0, 120)
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"revoked_at": NOW - timedelta(hours=1)},
        {"withdrawn_at": NOW - timedelta(hours=1)},
        {"valid_until": NOW - timedelta(minutes=1)},
    ],
)
def test_revoked_withdrawn_or_expired_support_gives_no_time(changes: dict[str, Any]) -> None:
    gone = stored(slot_confirmed_at=NOW - timedelta(days=1), **changes)
    assert gone.holds_hours(NOW) is False
    view = view_with(gone)
    assert item(view, "A-DESIGN").gap_min == 120
    assert item(view, "A-DESIGN").gap_if_confirmed_min == 120
    assert (view.support_confirmed_min, view.support_unconfirmed_min) == (0, 0)


def test_an_unanswered_request_expires_at_its_answer_time() -> None:
    late = stored(status=AcceptanceStatus.PENDING, answer_by=NOW - timedelta(minutes=1))
    assert late.state(NOW) is RequestState.EXPIRED
    assert stored(status=AcceptanceStatus.PENDING, answer_by=NOW).state(NOW) is (
        RequestState.PENDING
    )


def test_one_experts_time_is_counted_once_across_offers_and_parts() -> None:
    """v10 AT-R11: the same expert, the same two hours, asked for by two parts. Two offers of the
    same person still share one resource, so at most two hours are given in all."""
    first = stored("req-1", slot_confirmed_at=NOW, start=at(19, 13), part_id="A-P")
    second = stored(
        "req-2",
        offer_id="offer-a-second",
        slot_confirmed_at=NOW,
        start=at(19, 13),
        part_id="B-R",
    )
    view = view_with(first, second)
    given = sum(i.usable_min for i in view.items)
    without = sum(i.usable_min for i in view_with().items)
    assert given - without <= 120


def test_reading_an_old_version_never_brings_revoked_time_back() -> None:
    """v10 AT-R12: accepted on version 1, then revoked. Version 1 read again counts nothing."""
    revoked = stored(slot_confirmed_at=NOW - timedelta(days=1), revoked_at=NOW)
    second = next_version(
        FIRST, cycle_input(expectedRevision=1), dataset_id=DS, role=TsteRole.PL, now=NOW
    )
    for version in (FIRST, second):
        support = support_slots(version, (revoked,), EXPERTS, NOW)
        assert support == ()
        assert item(view_cycle(version, (FIRST, second), support), "A-DESIGN").gap_min == 120


# ---- the store refuses a stale write ----------------------------------------------------------


@pytest.fixture
def session() -> Iterator[Session]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with sessionmaker(engine, expire_on_commit=False)() as s:
        yield s
    engine.dispose()


def test_a_write_based_on_an_older_read_is_refused(session: Session) -> None:
    store = SqlAlchemyTstePersonStore(session)
    first = stored(status=AcceptanceStatus.PENDING)
    store.save_request(first)
    accepted = first.model_copy(update={"revision": 2})
    store.save_request(accepted)
    with pytest.raises(StaleWriteError):
        store.save_request(first.model_copy(update={"revision": 2}))
    with pytest.raises(StaleWriteError):
        store.save_request(first)  # a second "new" request with the same id
    assert store.get_request("req-1") == accepted


# ---- the API: switch, roles, versions ---------------------------------------------------------


def make(enabled: bool) -> Iterator[TestClient]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    app = create_app(
        settings=ApiSettings(environment=ApiEnvironment.TEST, tste_review_cycles=enabled),
        session_factory=sessionmaker(engine, expire_on_commit=False),
    )
    with TestClient(app) as client:
        yield client
    engine.dispose()


@pytest.fixture
def on() -> Iterator[TestClient]:
    yield from make(True)


@pytest.fixture
def off() -> Iterator[TestClient]:
    yield from make(False)


CYCLES = f"{BASE}/datasets/{DS}/review-cycles"


def create(c: TestClient, who: str = "pl", **changes: Any) -> Any:
    return c.post(CYCLES, json=cycle_body(**changes), headers=role(who))


def test_the_switch_is_off_by_default_and_then_nothing_is_there(off: TestClient) -> None:
    assert ApiSettings().tste_review_cycles is False
    assert create(off).status_code == 404
    assert off.get(f"{CYCLES}/SYN-2027-W03", headers=role("pl")).status_code == 404
    paths = off.app.openapi()["paths"]  # type: ignore[attr-defined]
    assert not [p for p in paths if "review-cycles" in p]


def test_a_pl_makes_versions_and_anyone_deciding_reads_them(on: TestClient) -> None:
    made = create(on)
    assert made.status_code == 201, made.text
    body = made.json()
    assert (body["revision"], body["latestRevision"]) == (1, 1)
    assert [i["gapMin"] for i in body["items"]] == [120, 0]
    again = create(on, expectedRevision=1, adjustment="correction")
    assert again.status_code == 201
    assert again.json()["revision"] == 2
    assert [h["adjustment"] for h in again.json()["history"]] == ["initial", "correction"]
    for who in ("pl", "staffing"):
        read = on.get(f"{CYCLES}/SYN-2027-W03", params={"revision": 1}, headers=role(who))
        assert read.status_code == 200
        assert (read.json()["revision"], read.json()["latestRevision"]) == (1, 2)


def test_each_part_shows_its_conditions_and_when_time_is_offered_never_by_whom(
    on: TestClient,
) -> None:
    allow_slots(on)
    create(on)
    ask(on, run_id(on), slot=SLOT)  # p-a's pending support for A-P
    body = on.get(f"{CYCLES}/SYN-2027-W03", headers=role("pl")).json()
    a = next(i for i in body["items"] if i["itemId"] == "A-DESIGN")
    prep, review = a["parts"]
    assert (prep["partId"], prep["minutes"], prep["allocatedMin"], prep["gapMin"]) == (
        "A-P",
        120,
        0,
        120,
    )
    assert prep["latest"] is not None and prep["requires"] == []
    assert prep["windows"] == [
        {"start": "2027-01-19T04:00:00Z", "minutes": 120, "confirmed": False, "source": "support"}
    ]
    assert (review["requires"], review["independent"]) == (["A-P"], True)
    assert [(w["source"], w["confirmed"]) for w in review["windows"]] == [("planned", True)]
    text = json.dumps(body)
    for word in ("shared-01", "support:", "p-a", "slotId", "resource"):
        assert word not in text


def test_the_view_gives_the_days_and_the_totals_so_the_screen_adds_nothing(
    on: TestClient,
) -> None:
    body = create(on).json()
    assert [d["day"] for d in body["days"]] == [
        "2027-01-18",
        "2027-01-19",
        "2027-01-20",
        "2027-01-21",
        "2027-01-22",
    ]
    totals = body["totals"]
    assert (totals["needMin"], totals["usableMin"], totals["gapMin"]) == (600, 480, 120)
    by_day = {i["itemId"]: i["byDay"] for i in body["items"]}
    assert by_day["A-DESIGN"] == [{"day": "2027-01-20", "minutes": 240}]
    assert by_day["B-MIGRATE"] == [{"day": "2027-01-21", "minutes": 240}]


@pytest.mark.parametrize("who", ["staffing", "member", "tno_hr", "admin"])
def test_only_a_pl_makes_a_version(on: TestClient, who: str) -> None:
    assert create(on, who).status_code == 403


@pytest.mark.parametrize("who", ["member", "tno_hr", "admin"])
def test_people_not_deciding_cannot_read_a_cycle(on: TestClient, who: str) -> None:
    create(on)
    assert on.get(f"{CYCLES}/SYN-2027-W03", headers=role(who)).status_code == 403


def test_stale_versions_and_moved_due_dates_are_refused(on: TestClient) -> None:
    create(on)
    stale = create(on, expectedRevision=7)
    assert (stale.status_code, stale.json()["error"]["code"]) == (409, "TSTE_STALE_REVISION")
    moved = cycle_body(expectedRevision=1)
    moved["items"][0]["due"] = at(21, 17)
    response = on.post(CYCLES, json=moved, headers=role("pl"))
    assert response.status_code == 422


def test_a_missing_cycle_and_another_datasets_cycle_look_the_same(on: TestClient) -> None:
    create(on)
    missing = on.get(f"{CYCLES}/NOPE", headers=role("pl"))
    elsewhere = on.get(f"{BASE}/datasets/no-such/review-cycles/SYN-2027-W03", headers=role("pl"))
    assert missing.status_code == 404
    assert elsewhere.status_code == 404
    assert (
        on.get(f"{CYCLES}/SYN-2027-W03", params={"revision": 9}, headers=role("pl")).status_code
        == 404
    )


def test_free_text_and_unknown_fields_are_refused(on: TestClient) -> None:
    response = on.post(CYCLES, json=cycle_body(note="個人的な事情"), headers=role("pl"))
    assert response.status_code == 422


# ---- support requests with a slot, and the person's revocation (M06, M07) --------------------


def run_id(c: TestClient) -> str:
    response = c.post(f"{BASE}/datasets/{DS}/scenarios", json={}, headers=role("pl"))
    assert response.status_code == 201
    value: str = response.json()["runId"]
    return value


def allow_slots(c: TestClient) -> None:
    response = c.put(
        f"{BASE}/me/support-offers/{AI_OFFER}",
        json={
            "datasetId": DS,
            "skillIds": ["TEC-AIDESIGN"],
            "supportType": "review",
            "maxHoursPerWeek": 3,
            "allowReviewSlots": True,
        },
        headers=member("p-a"),
    )
    assert response.status_code == 200, response.text


SLOT = {"cycleId": "SYN-2027-W03", "partId": "A-P", "start": at(19, 13), "minutes": 120}


def ask(c: TestClient, run: str, key: str | None = None, **extra: Any) -> Any:
    body = {"offerId": AI_OFFER, "roleId": "role-ai-design", "hoursPerWeek": 2, **extra}
    headers = role("pl")
    if key:
        headers["Idempotency-Key"] = key
    return c.post(f"{BASE}/scenarios/{run}/support-requests", json=body, headers=headers)


def answer(c: TestClient, request_id: str, key: str | None = None, **body: Any) -> Any:
    headers = member("p-a")
    if key:
        headers["Idempotency-Key"] = key
    return c.post(
        f"{BASE}/me/support-requests/{request_id}/answer",
        json={"response": "accept", **body},
        headers=headers,
    )


def revoke(c: TestClient, request_id: str, who: str = "p-a", **body: Any) -> Any:
    return c.post(
        f"{BASE}/me/support-requests/{request_id}/revoke", json=body or None, headers=member(who)
    )


def gap_of_a(c: TestClient) -> tuple[int, int]:
    body = c.get(f"{CYCLES}/SYN-2027-W03", headers=role("pl")).json()
    a = next(i for i in body["items"] if i["itemId"] == "A-DESIGN")
    return a["gapMin"], a["gapIfConfirmedMin"]


def test_a_slot_needs_review_cycles_switched_on(off: TestClient) -> None:
    response = ask(off, run_id(off), slot=SLOT)
    assert (response.status_code, response.json()["error"]["code"]) == (
        422,
        "TSTE_REVIEW_CYCLES_OFF",
    )


def test_a_slot_needs_the_experts_permission_and_a_real_part(on: TestClient) -> None:
    create(on)
    run = run_id(on)
    refused = ask(on, run, slot=SLOT)
    assert refused.status_code == 422
    assert "not allowed time slots" in refused.json()["error"]["message"]
    allow_slots(on)
    assert ask(on, run, slot={**SLOT, "partId": "NOPE"}).status_code == 422
    assert ask(on, run, slot={**SLOT, "cycleId": "NOPE"}).status_code == 422
    assert ask(on, run, slot=SLOT).status_code == 201


def test_the_slot_counts_only_after_accept_and_confirm_and_stops_after_revoke(
    on: TestClient,
) -> None:
    create(on)
    allow_slots(on)
    sent = ask(on, run_id(on), slot=SLOT)
    request_id = sent.json()["requestId"]
    assert gap_of_a(on) == (120, 0)  # pending: would cover it, does not yet
    accepted = answer(on, request_id)
    assert accepted.json()["state"] == "accepted"
    assert accepted.json()["slotConfirmedAt"] is None
    assert gap_of_a(on) == (120, 0)  # accepted alone is not the time being free
    # Confirming needs a fresh accept; this request is answered, so it is refused.
    assert answer(on, request_id, confirmSlot=True).status_code == 422


def test_accept_with_confirm_then_revoke_releases_the_time_once(on: TestClient) -> None:
    create(on)
    allow_slots(on)
    request_id = ask(on, run_id(on), slot=SLOT).json()["requestId"]
    confirmed = answer(on, request_id, confirmSlot=True)
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["revision"] == 2
    assert gap_of_a(on) == (0, 0)
    stale = revoke(on, request_id, expectedRevision=1)
    assert (stale.status_code, stale.json()["error"]["code"]) == (409, "TSTE_STALE_REVISION")
    assert revoke(on, request_id, who="p-b").status_code == 404  # nobody else's to revoke
    done = revoke(on, request_id, expectedRevision=2)
    assert done.status_code == 200
    assert (done.json()["state"], done.json()["revision"]) == ("revoked", 3)
    assert done.json()["acceptanceStatus"] == "accepted"  # the answer itself stays on record
    assert done.json()["revokedAt"] is not None
    assert gap_of_a(on) == (120, 120)
    assert revoke(on, request_id).status_code == 422  # released once


def test_only_an_accepted_request_can_be_revoked(on: TestClient) -> None:
    request_id = ask(on, run_id(on)).json()["requestId"]
    assert revoke(on, request_id).status_code == 422


def test_a_revoked_request_frees_the_experts_hours(on: TestClient) -> None:
    run = run_id(on)
    request_id = ask(on, run, hoursPerWeek=3).json()["requestId"]
    answer(on, request_id)
    assert ask(on, run, roleId="role-qa", hoursPerWeek=1).status_code == 422  # limit reached
    revoke(on, request_id)
    assert ask(on, run, roleId="role-qa", hoursPerWeek=1).status_code == 201


def test_the_same_retry_key_makes_one_request_and_a_new_body_is_refused(on: TestClient) -> None:
    run = run_id(on)
    first = ask(on, run, key="retry-key-0001")
    again = ask(on, run, key="retry-key-0001")
    assert (first.status_code, again.status_code) == (201, 201)
    assert first.json()["requestId"] == again.json()["requestId"]
    listed = on.get(f"{BASE}/scenarios/{run}/support-requests", headers=role("pl")).json()
    assert len(listed["requests"]) == 1
    different = ask(on, run, key="retry-key-0001", hoursPerWeek=1)
    assert (different.status_code, different.json()["error"]["code"]) == (
        409,
        "TSTE_RETRY_KEY_REUSED",
    )


def test_a_retried_answer_returns_the_first_result(on: TestClient) -> None:
    request_id = ask(on, run_id(on)).json()["requestId"]
    first = answer(on, request_id, key="answer-key-0001")
    again = answer(on, request_id, key="answer-key-0001")
    assert (first.status_code, again.status_code) == (200, 200)
    assert first.json() == again.json()


def withdraw(c: TestClient, run: str, request_id: str, key: str | None = None, **body: Any) -> Any:
    headers = role("pl")
    if key:
        headers["Idempotency-Key"] = key
    return c.post(
        f"{BASE}/scenarios/{run}/support-requests/{request_id}/withdraw",
        json=body or None,
        headers=headers,
    )


def test_a_withdrawal_after_the_expert_answered_is_refused_as_stale(off: TestClient) -> None:
    # Outside the switch too: withdrawing is an existing action (UI-27).
    run = run_id(off)
    request_id = ask(off, run).json()["requestId"]
    answer(off, request_id)  # the expert answers after the sender read revision 1
    stale = withdraw(off, run, request_id, expectedRevision=1)
    assert (stale.status_code, stale.json()["error"]["code"]) == (409, "TSTE_STALE_REVISION")
    done = withdraw(off, run, request_id, expectedRevision=2)
    assert done.status_code == 200, done.text
    assert (done.json()["state"], done.json()["revision"]) == ("withdrawn", 3)


def test_a_retried_withdrawal_returns_the_first_result(off: TestClient) -> None:
    run = run_id(off)
    request_id = ask(off, run).json()["requestId"]
    first = withdraw(off, run, request_id, key="withdraw-key-0001")
    again = withdraw(off, run, request_id, key="withdraw-key-0001")
    assert (first.status_code, again.status_code) == (200, 200)
    assert first.json() == again.json()
    # Without the key, a second withdrawal is still refused rather than done twice.
    assert withdraw(off, run, request_id).status_code == 422
    other = withdraw(off, run, request_id, key="withdraw-key-0001", expectedRevision=1)
    assert (other.status_code, other.json()["error"]["code"]) == (409, "TSTE_RETRY_KEY_REUSED")


def test_an_answer_after_its_time_is_refused(on: TestClient) -> None:
    past = (datetime.now(UTC) - timedelta(minutes=1)).isoformat()
    assert ask(on, run_id(on), answerBy=past).status_code == 422


def test_engine_drafts_say_they_are_drafts(on: TestClient) -> None:
    response = on.post(f"{BASE}/datasets/{DS}/scenarios", json={}, headers=role("pl"))
    plans = [r for s in response.json()["run"]["scenarios"] for r in s["supportPlan"]]
    assert plans
    assert all(r["isDraft"] is (r["requestId"].startswith("draft-")) for r in plans)
