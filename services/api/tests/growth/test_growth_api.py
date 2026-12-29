"""ADR-022 P-1: Growth Studio is the member's own, and nobody else's, in every direction."""

import json

import pytest
from fastapi.testclient import TestClient

from app.growth.domain.governance import GrowthAction, GrowthRole, is_allowed
from app.settings import ApiEnvironment
from tests.growth.support import ADMIN, BASE, ME, OTHER, body, make_client, who

SENTINEL = "SENTINEL-GROWTH-TEXT-6613"
EXPERIENCE = "SENTINEL-EXPERIENCE-4471"
OPPORTUNITY = "SENTINEL-OPPORTUNITY-9082"
URL = f"{BASE}/me/profile"


@pytest.fixture
def client() -> TestClient:
    return next(make_client())


def save(client: TestClient, headers: dict[str, str] = ME, **changes: object) -> dict[str, object]:
    done = client.put(URL, json=body(**changes), headers=headers)
    assert done.status_code == 200, done.text
    data: dict[str, object] = done.json()
    return data


# ---- the member's own use ----


def test_a_member_with_nothing_written_sees_an_empty_profile_and_no_penalty(
    client: TestClient,
) -> None:
    seen = client.get(URL, headers=ME).json()
    assert seen["profile"] is None
    assert "不利になりません" in seen["note"]


def test_a_member_writes_reads_changes_and_deletes_their_own_profile(client: TestClient) -> None:
    first = save(client, focus=["一つ目（合成）"])
    seen = client.get(URL, headers=ME).json()["profile"]
    assert seen["focus"] == ["一つ目（合成）"] and seen["supportMode"] == "challenge"
    changed = save(client, supportMode="structured_support", focus=["二つ目（合成）"])
    assert changed["createdAt"] == first["createdAt"]
    assert client.get(URL, headers=ME).json()["profile"]["supportMode"] == "structured_support"
    assert client.delete(URL, headers=ME).status_code == 204
    assert client.get(URL, headers=ME).json()["profile"] is None
    assert client.delete(URL, headers=ME).status_code == 204  # nothing there: not an error


def test_the_support_mode_is_a_choice_that_can_be_left_empty_or_changed(
    client: TestClient,
) -> None:
    assert save(client, supportMode=None)["supportMode"] is None
    assert save(client, supportMode="challenge")["supportMode"] == "challenge"
    assert save(client, supportMode="structured_support")["supportMode"] == "structured_support"
    assert save(client, supportMode=None)["supportMode"] is None


def test_the_member_can_take_everything_out_in_one_document(client: TestClient) -> None:
    save(client, experiences=[EXPERIENCE], chosenOpportunities=[OPPORTUNITY])
    exported = client.get(f"{BASE}/me/export", headers=ME).json()
    assert exported["format"] == "growth-export-v1" and exported["exportedAt"]
    disposition = client.get(f"{BASE}/me/export", headers=ME).headers["content-disposition"]
    assert disposition == 'attachment; filename="growth-export.json"'
    assert exported["profile"]["experiences"] == [EXPERIENCE]
    assert exported["profile"]["chosenOpportunities"] == [OPPORTUNITY]
    assert client.get(URL, headers=ME).json()["profile"] is not None  # not a move


def test_the_view_says_who_can_and_cannot_read_it_and_how_long_it_is_kept(
    client: TestClient,
) -> None:
    seen = client.get(URL, headers=ME).json()
    assert seen["retentionDays"] == 365
    assert "自分だけ" in seen["note"] and "評価・配置・集計にも使いません" in seen["note"]


# ---- nobody else ----


def test_one_member_never_sees_touches_or_exports_another_members_profile(
    client: TestClient,
) -> None:
    save(client, focus=[SENTINEL])
    assert client.get(URL, headers=OTHER).json()["profile"] is None
    assert SENTINEL not in client.get(f"{BASE}/me/export", headers=OTHER).text
    save(client, OTHER, focus=["別の人（合成）"])
    assert client.delete(URL, headers=OTHER).status_code == 204
    assert client.get(URL, headers=ME).json()["profile"]["focus"] == [SENTINEL]  # theirs went only


@pytest.mark.parametrize("role", ["pl", "lead", "sponsor", "mentor", "hr"])
def test_no_other_role_exists(client: TestClient, role: str) -> None:
    assert client.get(URL, headers=who(role, "x")).status_code == 400


def test_an_administrator_is_refused_every_way_into_the_profile(client: TestClient) -> None:
    save(client, focus=[SENTINEL])
    for response in (
        client.get(URL, headers=ADMIN),
        client.get(f"{BASE}/me/export", headers=ADMIN),
        client.put(URL, json=body(), headers=ADMIN),
        client.delete(URL, headers=ADMIN),
    ):
        assert response.status_code == 403
        assert SENTINEL not in response.text
    assert client.get(URL, headers=ME).json()["profile"]["focus"] == [SENTINEL]


def test_only_the_administrator_reads_the_trail_and_members_do_not(client: TestClient) -> None:
    assert client.get(f"{BASE}/audit", headers=ME).status_code == 403
    assert client.get(f"{BASE}/audit", headers=ADMIN).status_code == 200


def test_the_permissions_table_says_the_same() -> None:
    own = {
        GrowthAction.VIEW_OWN,
        GrowthAction.WRITE_OWN,
        GrowthAction.EXPORT_OWN,
        GrowthAction.DELETE_OWN,
    }
    for action in GrowthAction:
        assert is_allowed(GrowthRole.MEMBER, action) is (action in own)
        assert is_allowed(GrowthRole.ADMIN, action) is (action is GrowthAction.VIEW_AUDIT)


# ---- what is kept about it ----


def test_the_trail_holds_codes_only_never_text(client: TestClient) -> None:
    save(client, focus=[SENTINEL], experiences=[EXPERIENCE], chosenOpportunities=[OPPORTUNITY])
    client.get(URL, headers=ME)
    client.get(f"{BASE}/me/export", headers=ME)
    client.delete(URL, headers=ME)
    client.get(URL, headers=ADMIN)  # a refusal is recorded too
    text = json.dumps(client.get(f"{BASE}/audit", headers=ADMIN).json(), ensure_ascii=False)
    for secret in (SENTINEL, EXPERIENCE, OPPORTUNITY, "challenge"):
        assert secret not in text
    events = client.get(f"{BASE}/audit", headers=ADMIN).json()["events"]
    details = {e["detail"] for e in events}
    assert {"growth_saved", "growth_view", "growth_export", "growth_removed"} <= details
    assert any(e["outcome"] == "denied" and e["actorRole"] == "admin" for e in events)


# ---- what is accepted ----


@pytest.mark.parametrize(
    "bad",
    [
        {"shareWith": "mentor"},
        {"visibility": "team"},
        {"score": 3},
        {"recommended": ["x"]},
        {"supportMode": "fast_track"},
        {"supportMode": "Challenge"},
        {"focus": ["   "]},
        {"focus": ["あ" * 201]},
        {"focus": ["a", "b", "c", "d", "e", "f"]},
        {"focus": ["同じ", "同じ"]},
        {"experiences": [f"e{i}" for i in range(11)]},
        {"chosenOpportunities": [f"o{i}" for i in range(11)]},
        {"chosenOpportunities": "not a list"},
    ],
)
def test_nothing_that_shares_scores_recommends_or_overflows_is_accepted(
    client: TestClient, bad: dict[str, object]
) -> None:
    sent = client.put(URL, json={**body(), **bad}, headers=ME)
    assert sent.status_code == 422
    assert client.get(URL, headers=ME).json()["profile"] is None


def test_the_limits_are_exactly_as_stated(client: TestClient) -> None:
    ok = body(
        focus=[f"f{i}" for i in range(5)],
        experiences=[f"e{i}" for i in range(10)],
        chosenOpportunities=[f"o{i}" for i in range(10)],
    )
    assert client.put(URL, json=ok, headers=ME).status_code == 200
    longest = body(focus=["あ" * 200])
    assert client.put(URL, json=longest, headers=ME).status_code == 200


# ---- the switch and the identity ----


def test_with_the_flag_off_there_are_no_routes_and_none_in_the_contract() -> None:
    off = next(make_client(growth=False))
    assert off.get(URL, headers=ME).status_code == 404
    assert not [p for p in off.get("/openapi.json").json()["paths"] if "/growth" in p]


def test_without_identity_nothing_is_read(client: TestClient) -> None:
    assert client.get(URL).status_code == 401


def test_in_production_without_a_verified_identity_everything_is_refused() -> None:
    production = next(make_client(ApiEnvironment.PRODUCTION))
    response = production.get(URL, headers=ME)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "GROWTH_AUTH_NOT_CONFIGURED"
