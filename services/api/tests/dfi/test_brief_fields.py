"""ADR-021 S-1: the purpose and the impact if undecided. Free text, kept in the request only."""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.dfi.domain.request import JudgmentRequest
from tests.dfi.test_api import BASE, MEMBER, PL, body, due, make_client, pending, who

PURPOSE = "目的の文:SENTINEL-PURPOSE-7731"
IMPACT = "影響の文:SENTINEL-IMPACT-4482"
SENTINELS = ("SENTINEL-PURPOSE-7731", "SENTINEL-IMPACT-4482")


@pytest.fixture
def client() -> Iterator[TestClient]:
    yield from make_client(analytics=True, min_cell=2)


def file(client: TestClient, **extra: Any) -> str:
    created = client.post(f"{BASE}/requests", json=body(**extra), headers=MEMBER)
    assert created.status_code == 201, created.text
    request_id: str = created.json()["request"]["requestId"]
    assert client.post(f"{BASE}/requests/{request_id}/submit", headers=MEMBER).status_code == 200
    return request_id


def test_the_two_fields_are_kept_and_read_back(client: TestClient) -> None:
    request_id = file(client, purpose=PURPOSE, impactIfUndecided=IMPACT)
    seen = client.get(f"{BASE}/requests/{request_id}", headers=MEMBER).json()["request"]
    assert (seen["purpose"], seen["impactIfUndecided"]) == (PURPOSE, IMPACT)


def test_both_are_optional_and_absent_ones_read_as_null(client: TestClient) -> None:
    request_id = pending(client)
    seen = client.get(f"{BASE}/requests/{request_id}", headers=MEMBER).json()["request"]
    assert seen["purpose"] is None and seen["impactIfUndecided"] is None
    only = file(client, purpose=PURPOSE)
    one = client.get(f"{BASE}/requests/{only}", headers=MEMBER).json()["request"]
    assert (one["purpose"], one["impactIfUndecided"]) == (PURPOSE, None)


def test_a_reviewer_who_may_read_the_request_reads_them_and_nobody_else_does(
    client: TestClient,
) -> None:
    request_id = file(client, purpose=PURPOSE, impactIfUndecided=IMPACT)
    reviewer = client.get(f"{BASE}/requests/{request_id}", headers=PL)
    assert reviewer.json()["request"]["purpose"] == PURPOSE
    # Another member who is not the requester does not even learn that it exists.
    other = client.get(f"{BASE}/requests/{request_id}", headers=who("member", "m-other"))
    assert other.status_code == 404 and SENTINELS[0] not in other.text
    assert client.get(f"{BASE}/requests/{request_id}", headers=who("admin", "a")).status_code == 403
    listed = client.get(f"{BASE}/requests", headers=who("member", "m-other")).text
    assert not any(s in listed for s in SENTINELS)


def test_the_text_never_reaches_the_history_the_audit_or_the_analysis(client: TestClient) -> None:
    request_id = file(client, purpose=PURPOSE, impactIfUndecided=IMPACT)
    client.post(f"{BASE}/requests/{request_id}/request-info", json={"reason": "教えて"}, headers=PL)
    client.post(
        f"{BASE}/requests/{request_id}/resubmit",
        json={"question": "更新した質問", "decisionType": "verification_scope_change",
              "dueAt": due(), "purpose": PURPOSE, "impactIfUndecided": IMPACT},
        headers=MEMBER,
    )  # fmt: skip
    kept = client.get(f"{BASE}/requests/{request_id}", headers=PL).json()["request"]
    assert (kept["revision"], kept["purpose"], kept["impactIfUndecided"]) == (2, PURPOSE, IMPACT)
    history = client.get(f"{BASE}/requests/{request_id}/history", headers=MEMBER).text
    audit = client.get(f"{BASE}/audit", headers=who("admin", "a")).text
    analysis = client.get(f"{BASE}/analytics", headers=PL).text
    for name, text in (("history", history), ("audit", audit), ("analysis", analysis)):
        assert not any(s in text for s in SENTINELS), name
    assert "view_request" in audit  # the reads are logged, as codes


def test_a_resubmission_sets_them_again_and_leaving_them_out_clears_them(
    client: TestClient,
) -> None:
    request_id = file(client, purpose=PURPOSE, impactIfUndecided=IMPACT)
    client.post(f"{BASE}/requests/{request_id}/request-info", json={"reason": "x"}, headers=PL)
    again = client.post(
        f"{BASE}/requests/{request_id}/resubmit",
        json={"question": "q", "decisionType": "verification_scope_change", "dueAt": due()},
        headers=MEMBER,
    ).json()["request"]
    assert again["purpose"] is None and again["impactIfUndecided"] is None


@pytest.mark.parametrize("field", ["purpose", "impactIfUndecided"])
def test_a_field_is_one_to_five_hundred_characters(client: TestClient, field: str) -> None:
    for bad in ("", "   ", "あ" * 501):
        refused = client.post(f"{BASE}/requests", json=body(**{field: bad}), headers=MEMBER)
        assert refused.status_code == 422, (field, len(bad))
    ok = client.post(f"{BASE}/requests", json=body(**{field: "あ" * 500}), headers=MEMBER)
    assert ok.status_code == 201


def test_no_option_can_be_marked_as_recommended(client: TestClient) -> None:
    for extra in ({"recommendedOption": "追加する"}, {"recommended": True}, {"preferred": 0}):
        refused = client.post(f"{BASE}/requests", json=body(**extra), headers=MEMBER)
        assert refused.status_code == 422, extra
    assert "recommend" not in " ".join(JudgmentRequest.model_fields)


def test_a_request_stored_before_these_fields_existed_still_reads() -> None:
    old = (
        '{"requestId":"old-1","projectRef":"p","taskRef":null,"requesterRef":"r","question":"q",'
        '"decisionType":"d","riskFlags":[],"options":[],"sourceRefs":[],"dueAt":"2026-11-20T09:00:00Z",'
        '"revision":1,"status":"draft","classification":null,"reviewNote":null,'
        '"dataClass":"synthetic","mode":"shadow"}'
    )
    loaded = JudgmentRequest.model_validate_json(old)
    assert loaded.purpose is None and loaded.impact_if_undecided is None
