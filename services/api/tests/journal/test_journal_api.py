"""ADR-021 S-4b: the Learning Journal is the member's own, and nobody else's, in every direction."""

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.journal.domain.governance import JournalAction, JournalRole, is_allowed
from app.settings import ApiEnvironment
from tests.journal.support import ADMIN, BASE, ME, OTHER, body, make_client, who

SENTINEL = "SENTINEL-JOURNAL-TEXT-5521"
NEXT = "SENTINEL-NEXT-STEP-8842"


@pytest.fixture
def client() -> TestClient:
    return next(make_client())


def create(client: TestClient, headers: dict[str, str] = ME, **changes: Any) -> dict[str, object]:
    done = client.post(f"{BASE}/me/entries", json=body(**changes), headers=headers)
    assert done.status_code == 201, done.text
    data: dict[str, object] = done.json()
    return data


# ---- the member's own use ----


def test_a_member_writes_reads_changes_and_deletes_their_own_entries(client: TestClient) -> None:
    first = create(client, entryOn="2026-12-01", learned="一つ目（合成）")
    second = create(
        client, entryOn="2026-12-09", learned="二つ目（合成）", nextStep="次の一歩（合成）"
    )
    listed = client.get(f"{BASE}/me/entries", headers=ME).json()
    assert [e["learned"] for e in listed["entries"]] == ["二つ目（合成）", "一つ目（合成）"]
    assert listed["entries"][0]["nextStep"] == "次の一歩（合成）"
    assert listed["entries"][1]["nextStep"] is None
    changed = client.put(
        f"{BASE}/me/entries/{first['entryId']}",
        json=body(entryOn="2026-12-12", learned="直した（合成）"),
        headers=ME,
    )
    assert changed.status_code == 200
    assert changed.json()["createdAt"] == first["createdAt"]
    after = client.get(f"{BASE}/me/entries", headers=ME).json()["entries"]
    assert [e["learned"] for e in after] == ["直した（合成）", "二つ目（合成）"]
    assert client.delete(f"{BASE}/me/entries/{second['entryId']}", headers=ME).status_code == 204
    assert len(client.get(f"{BASE}/me/entries", headers=ME).json()["entries"]) == 1
    assert client.delete(f"{BASE}/me/entries", headers=ME).status_code == 204
    assert client.get(f"{BASE}/me/entries", headers=ME).json()["entries"] == []


def test_the_member_can_take_everything_out_in_one_document(client: TestClient) -> None:
    create(client, learned="書き出し用（合成）")
    exported = client.get(f"{BASE}/me/export", headers=ME).json()
    assert exported["format"] == "journal-export-v1"
    disposition = client.get(f"{BASE}/me/export", headers=ME).headers["content-disposition"]
    assert disposition == 'attachment; filename="journal-export.json"'
    assert exported["exportedAt"]
    assert [e["learned"] for e in exported["entries"]] == ["書き出し用（合成）"]
    assert len(client.get(f"{BASE}/me/entries", headers=ME).json()["entries"]) == 1  # not a move


def test_the_list_says_who_can_and_cannot_read_it_and_how_long_it_is_kept(
    client: TestClient,
) -> None:
    listed = client.get(f"{BASE}/me/entries", headers=ME).json()
    assert listed["retentionDays"] == 365 and listed["maxEntries"] == 500
    assert "自分だけ" in listed["note"] and "評価・配置・集計にも使いません" in listed["note"]


# ---- nobody else ----


def test_one_member_never_sees_touches_or_exports_another_members_entries(
    client: TestClient,
) -> None:
    mine = create(client, learned=SENTINEL)
    assert client.get(f"{BASE}/me/entries", headers=OTHER).json()["entries"] == []
    assert SENTINEL not in client.get(f"{BASE}/me/export", headers=OTHER).text
    url = f"{BASE}/me/entries/{mine['entryId']}"
    assert client.put(url, json=body(learned="上書き"), headers=OTHER).status_code == 404
    assert client.delete(url, headers=OTHER).status_code == 404
    assert client.delete(f"{BASE}/me/entries", headers=OTHER).status_code == 204  # their own: none
    still = client.get(f"{BASE}/me/entries", headers=ME).json()["entries"]
    assert [e["learned"] for e in still] == [SENTINEL]


def test_somebody_elses_entry_looks_exactly_like_one_that_does_not_exist(
    client: TestClient,
) -> None:
    mine = create(client)
    theirs = client.delete(f"{BASE}/me/entries/{mine['entryId']}", headers=OTHER)
    nothing = client.delete(f"{BASE}/me/entries/jr-0000000000000000", headers=OTHER)
    same = {k: v for k, v in theirs.json()["error"].items() if k != "requestId"}
    assert theirs.status_code == nothing.status_code == 404
    assert same == {k: v for k, v in nothing.json()["error"].items() if k != "requestId"}


@pytest.mark.parametrize("role", ["pl", "lead", "sponsor", "mentor", "hr"])
def test_no_other_role_exists(client: TestClient, role: str) -> None:
    assert client.get(f"{BASE}/me/entries", headers=who(role, "x")).status_code == 400


def test_an_administrator_is_refused_every_way_into_the_entries(client: TestClient) -> None:
    mine = create(client, learned=SENTINEL)
    url = f"{BASE}/me/entries/{mine['entryId']}"
    for response in (
        client.get(f"{BASE}/me/entries", headers=ADMIN),
        client.get(f"{BASE}/me/export", headers=ADMIN),
        client.post(f"{BASE}/me/entries", json=body(), headers=ADMIN),
        client.put(url, json=body(), headers=ADMIN),
        client.delete(url, headers=ADMIN),
        client.delete(f"{BASE}/me/entries", headers=ADMIN),
    ):
        assert response.status_code == 403
        assert SENTINEL not in response.text
    assert len(client.get(f"{BASE}/me/entries", headers=ME).json()["entries"]) == 1


def test_only_the_administrator_reads_the_trail_and_members_do_not(client: TestClient) -> None:
    assert client.get(f"{BASE}/audit", headers=ME).status_code == 403
    assert client.get(f"{BASE}/audit", headers=ADMIN).status_code == 200


def test_the_permissions_table_says_the_same() -> None:
    own = {
        JournalAction.VIEW_OWN,
        JournalAction.WRITE_OWN,
        JournalAction.EXPORT_OWN,
        JournalAction.DELETE_OWN,
    }
    for action in JournalAction:
        assert is_allowed(JournalRole.MEMBER, action) is (action in own)
        assert is_allowed(JournalRole.ADMIN, action) is (action is JournalAction.VIEW_AUDIT)


# ---- what is kept about it ----


def test_the_trail_holds_codes_only_never_text_ids_or_dates(client: TestClient) -> None:
    made = create(client, learned=SENTINEL, nextStep=NEXT, entryOn="2031-03-04")
    client.put(
        f"{BASE}/me/entries/{made['entryId']}", json=body(learned=SENTINEL + "2"), headers=ME
    )
    client.get(f"{BASE}/me/entries", headers=ME)
    client.get(f"{BASE}/me/export", headers=ME)
    client.delete(f"{BASE}/me/entries/{made['entryId']}", headers=ME)
    client.delete(f"{BASE}/me/entries", headers=ME)
    client.get(f"{BASE}/me/entries", headers=ADMIN)  # a refusal is recorded too
    text = json.dumps(client.get(f"{BASE}/audit", headers=ADMIN).json(), ensure_ascii=False)
    for secret in (SENTINEL, NEXT, str(made["entryId"]), "2031-03-04"):
        assert secret not in text
    events = client.get(f"{BASE}/audit", headers=ADMIN).json()["events"]
    details = {e["detail"] for e in events}
    assert {
        "journal_created",
        "journal_updated",
        "journal_list",
        "journal_export",
        "journal_removed",
        "journal_removed_all",
    } <= details
    assert any(e["outcome"] == "denied" and e["actorRole"] == "admin" for e in events)


# ---- what is accepted ----


@pytest.mark.parametrize(
    "bad",
    [
        {"shareWith": "mentor"},
        {"visibility": "team"},
        {"score": 3},
        {"learned": "   "},
        {"learned": "あ" * 1001},
        {"nextStep": "あ" * 501},
        {"entryOn": "not-a-date"},
    ],
)
def test_nothing_that_shares_scores_or_overflows_is_accepted(
    client: TestClient, bad: dict[str, object]
) -> None:
    sent = client.post(f"{BASE}/me/entries", json={**body(), **bad}, headers=ME)
    assert sent.status_code == 422
    assert client.get(f"{BASE}/me/entries", headers=ME).json()["entries"] == []


def test_an_entry_id_must_have_the_shape_the_server_gives(client: TestClient) -> None:
    assert client.delete(f"{BASE}/me/entries/not-an-id", headers=ME).status_code == 422
    assert client.put(f"{BASE}/me/entries/../x", json=body(), headers=ME).status_code in (404, 405)


def test_the_number_of_entries_is_limited(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.journal.application.service.MAX_ENTRIES", 2)
    create(client)
    create(client)
    full = client.post(f"{BASE}/me/entries", json=body(), headers=ME)
    assert full.status_code == 409 and full.json()["error"]["code"] == "JOURNAL_LIMIT_REACHED"
    assert create(client, headers=OTHER)  # another member is not affected


def test_a_refusal_at_the_limit_is_on_the_trail_as_denied(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """FR-GRW-01.3: not only as the allowed attempt."""
    monkeypatch.setattr("app.journal.application.service.MAX_ENTRIES", 1)
    create(client)
    assert client.post(f"{BASE}/me/entries", json=body(), headers=ME).status_code == 409
    events = client.get(f"{BASE}/audit", headers=ADMIN).json()["events"]
    assert any(e["outcome"] == "denied" and e["detail"] == "journal_limit" for e in events)


# ---- the switch and the identity ----


def test_with_the_flag_off_there_are_no_routes_and_none_in_the_contract() -> None:
    off = next(make_client(journal=False))
    assert off.get(f"{BASE}/me/entries", headers=ME).status_code == 404
    assert not [p for p in off.get("/openapi.json").json()["paths"] if "/journal" in p]


def test_without_identity_nothing_is_read(client: TestClient) -> None:
    assert client.get(f"{BASE}/me/entries").status_code == 401


def test_in_production_without_a_verified_identity_everything_is_refused() -> None:
    production = next(make_client(ApiEnvironment.PRODUCTION))
    response = production.get(f"{BASE}/me/entries", headers=ME)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "JOURNAL_AUTH_NOT_CONFIGURED"
