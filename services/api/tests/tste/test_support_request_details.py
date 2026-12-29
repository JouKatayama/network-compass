"""UI-27: a support request says what it is for and by when, and its sender may take it back.

The purpose is a fixed list (no free text, so a request never carries a private consultation).
A withdrawn request is kept for the trail but holds no hours and blocks no new request.
"""

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.tste.fixtures.demo import AS_OF
from tests.tste.test_decisions import BASE, client, role
from tests.tste.test_personal import AI_OFFER, DS, answer, member, new_run, stretch_scenario

__all__ = ["client"]


def send(
    c: TestClient, run_id: str, who: str = "pl", actor: str | None = None, **extra: Any
) -> Any:
    body = {"offerId": AI_OFFER, "roleId": "role-ai-design", "hoursPerWeek": 3, **extra}
    return c.post(
        f"{BASE}/scenarios/{run_id}/support-requests", json=body, headers=role(who, actor=actor)
    )


def withdraw(
    c: TestClient, run_id: str, request_id: str, who: str = "pl", actor: str | None = None
) -> Any:
    return c.post(
        f"{BASE}/scenarios/{run_id}/support-requests/{request_id}/withdraw",
        headers=role(who, actor=actor),
    )


def listed(c: TestClient, run_id: str) -> list[dict[str, Any]]:
    body = c.get(f"{BASE}/scenarios/{run_id}/support-requests", headers=role("pl")).json()
    requests: list[dict[str, Any]] = body["requests"]
    return requests


def incoming(c: TestClient) -> list[dict[str, Any]]:
    body = c.get(f"{BASE}/me/support-requests?datasetId={DS}", headers=member("p-a")).json()
    requests: list[dict[str, Any]] = body["requests"]
    return requests


def test_purpose_and_date_reach_the_sender_and_the_expert(client: TestClient) -> None:
    run_id = new_run(client)["runId"]
    sent = send(client, run_id, purpose="review", neededBy=AS_OF.isoformat())
    assert sent.status_code == 201, sent.text
    assert (sent.json()["purpose"], sent.json()["neededBy"]) == ("review", AS_OF.isoformat())
    assert [(r["purpose"], r["neededBy"]) for r in listed(client, run_id)] == [
        ("review", AS_OF.isoformat())
    ]
    assert [(r["purpose"], r["neededBy"]) for r in incoming(client)] == [
        ("review", AS_OF.isoformat())
    ]


def test_both_are_optional(client: TestClient) -> None:
    sent = send(client, new_run(client)["runId"])
    assert sent.status_code == 201
    assert (sent.json()["purpose"], sent.json()["neededBy"], sent.json()["withdrawnAt"]) == (
        None,
        None,
        None,
    )


@pytest.mark.parametrize(
    "extra",
    [
        {"purpose": "chat"},
        {"purpose": "private_consultation"},
        {"neededBy": "2026-11-08"},  # the day before the dataset's date
        {"neededBy": "not-a-date"},
        {"note": "free text is not accepted"},
    ],
)
def test_an_unknown_purpose_a_past_date_or_free_text_is_refused(
    client: TestClient, extra: dict[str, Any]
) -> None:
    assert send(client, new_run(client)["runId"], **extra).status_code == 422


def test_the_sender_takes_a_request_back_and_its_hours_are_released(client: TestClient) -> None:
    before = stretch_scenario(new_run(client))["supportPlan"]
    run_id = new_run(client)["runId"]
    request_id = send(client, run_id).json()["requestId"]
    assert send(client, run_id, hoursPerWeek=1).status_code == 422  # same role and expert
    assert stretch_scenario(new_run(client))["supportPlan"] != before
    taken = withdraw(client, run_id, request_id)
    assert taken.status_code == 200, taken.text
    assert taken.json()["withdrawnAt"] is not None
    assert listed(client, run_id)[0]["withdrawnAt"] is not None
    assert incoming(client)[0]["withdrawnAt"] is not None
    assert stretch_scenario(new_run(client))["supportPlan"] == before  # as if never sent
    assert send(client, run_id).status_code == 201  # the hours are free again


def test_an_accepted_request_may_be_taken_back_and_stops_counting(client: TestClient) -> None:
    run_id = new_run(client)["runId"]
    request_id = send(client, run_id).json()["requestId"]
    assert answer(client, request_id, "accept").status_code == 200
    assert stretch_scenario(new_run(client))["metrics"]["supportHoursConfirmed"] == 3
    assert withdraw(client, run_id, request_id).status_code == 200
    assert stretch_scenario(new_run(client))["metrics"]["supportHoursConfirmed"] == 0


def test_a_withdrawn_request_cannot_be_answered_or_withdrawn_again(client: TestClient) -> None:
    run_id = new_run(client)["runId"]
    request_id = send(client, run_id).json()["requestId"]
    assert withdraw(client, run_id, request_id).status_code == 200
    assert answer(client, request_id, "accept").status_code == 422
    assert withdraw(client, run_id, request_id).status_code == 422


def test_a_declined_request_cannot_be_withdrawn(client: TestClient) -> None:
    run_id = new_run(client)["runId"]
    request_id = send(client, run_id).json()["requestId"]
    assert answer(client, request_id, "decline").status_code == 200
    assert withdraw(client, run_id, request_id).status_code == 422


def test_to_anyone_but_the_sender_the_request_does_not_exist(client: TestClient) -> None:
    run_id = new_run(client)["runId"]
    other_run = new_run(client)["runId"]
    request_id = send(client, run_id, actor="pl-1").json()["requestId"]
    assert withdraw(client, run_id, request_id, actor="pl-2").status_code == 404
    assert withdraw(client, run_id, request_id).status_code == 404  # no id is not the same actor
    assert withdraw(client, run_id, request_id, who="staffing", actor="pl-1").status_code == 404
    assert withdraw(client, other_run, request_id, actor="pl-1").status_code == 404
    assert withdraw(client, run_id, "req-ghost", actor="pl-1").status_code == 404
    for name in ("member", "tno_hr", "admin"):
        assert withdraw(client, run_id, request_id, who=name, actor="pl-1").status_code == 403
    assert listed(client, run_id)[0]["withdrawnAt"] is None
    assert withdraw(client, run_id, request_id, actor="pl-1").status_code == 200


def test_the_list_says_which_requests_the_caller_sent(client: TestClient) -> None:
    """FR-TSTE-10.11: the screen offers to take back only these; the same rule as withdrawing."""
    run_id = new_run(client)["runId"]
    sent = send(client, run_id, actor="pl-1").json()
    assert sent["sentByYou"] is True

    def seen_by(who: str, actor: str | None) -> bool:
        url = f"{BASE}/scenarios/{run_id}/support-requests"
        body = client.get(url, headers=role(who, actor=actor)).json()
        mine: bool = body["requests"][0]["sentByYou"]
        return mine

    assert seen_by("pl", "pl-1") is True
    assert seen_by("pl", "pl-2") is False
    assert seen_by("pl", None) is False
    assert seen_by("staffing", "pl-1") is False


def test_withdrawing_is_audited_without_content(client: TestClient) -> None:
    run_id = new_run(client)["runId"]
    request_id = send(client, run_id, purpose="kickoff").json()["requestId"]
    withdraw(client, run_id, request_id)
    events = client.get(f"{BASE}/audit?limit=200", headers=role("admin")).json()["events"]
    mine = [e for e in events if e["detail"] == "withdraw_request"]
    assert len(mine) == 1 and mine[0]["outcome"] == "allowed"
    assert "kickoff" not in json.dumps(events)
