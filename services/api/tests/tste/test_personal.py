"""TSTE-007: what a person declares, support offers and their acceptance."""

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.tste.domain.enums import Purpose
from app.tste.domain.models import SharedPreference
from app.tste.domain.personal import PersonInputs, apply_person_inputs, revoke_preference
from app.tste.fixtures.demo import AI_DESIGN, build_five_person_demo
from tests.tste.test_decisions import BASE, SECRET, client, decide, make_client, role, scenario

__all__ = ["client"]

DS = "demo-five"
AI_OFFER = "offer-a-ai-review"


def member(person: str) -> dict[str, str]:
    return role("member", actor=person)


def get_profile(c: TestClient, person: str = "p-c") -> dict[str, Any]:
    response = c.get(f"{BASE}/me/profile", params={"datasetId": DS}, headers=member(person))
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def put_pref(c: TestClient, person: str = "p-c", **fields: Any) -> Any:
    body = {"datasetId": DS, "useForComparison": False, **fields}
    return c.put(f"{BASE}/me/preferences", json=body, headers=member(person))


def new_run(c: TestClient) -> dict[str, Any]:
    response = c.post(f"{BASE}/datasets/{DS}/scenarios", json={}, headers=role("pl"))
    assert response.status_code == 201
    body: dict[str, Any] = response.json()
    return body


def purposes(run: dict[str, Any]) -> set[str]:
    return {p for s in run["run"]["scenarios"] for p in s["purposes"]}


def unavailable(run: dict[str, Any]) -> dict[str, str]:
    return {u["purpose"]: u["reasonCode"] for u in run["run"]["unavailablePurposes"]}


def stretch_scenario(run: dict[str, Any]) -> dict[str, Any]:
    return next(s for s in run["run"]["scenarios"] if "growth" in s["purposes"])


# ---- domain ---------------------------------------------------------------------------------


def test_person_inputs_replace_by_key_and_add_the_rest() -> None:
    base = build_five_person_demo()
    mine = SharedPreference(
        preference_id="pref-p-c", person_id="p-c", disclosure_scope=(), career_goals=("x",)
    )
    merged = apply_person_inputs(base, PersonInputs(preferences=(mine,)))
    assert [p.person_id for p in merged.preferences].count("p-c") == 1
    assert next(p for p in merged.preferences if p.person_id == "p-c").disclosure_scope == ()
    assert any(p.person_id == "p-d" for p in merged.preferences)
    assert base.preferences != merged.preferences


def test_revoking_keeps_the_record_but_makes_it_unusable() -> None:
    from datetime import date

    original = SharedPreference(
        preference_id="p",
        person_id="p-c",
        disclosure_scope=(Purpose.SCENARIO_COMPARISON,),
        stretch_skill_ids=(AI_DESIGN,),
    )
    revoked = revoke_preference(original)
    assert revoked.revoked and revoked.disclosure_scope == ()
    assert revoked.stretch_skill_ids == original.stretch_skill_ids
    assert original.is_usable_for(Purpose.SCENARIO_COMPARISON, date(2026, 11, 9))
    assert not revoked.is_usable_for(Purpose.SCENARIO_COMPARISON, date(2026, 11, 9))


# ---- access and identity ---------------------------------------------------------------------


@pytest.mark.parametrize("name", ["pl", "staffing", "tno_hr", "admin"])
def test_only_members_use_the_personal_screens(client: TestClient, name: str) -> None:
    urls = [
        ("GET", f"{BASE}/me/profile?datasetId={DS}"),
        ("GET", f"{BASE}/me/support-requests?datasetId={DS}"),
        ("GET", f"{BASE}/me/decisions?datasetId={DS}"),
        ("GET", f"{BASE}/me/activity"),
    ]
    for method, url in urls:
        response = client.request(method, url, headers=role(name, actor="p-c"))
        assert response.status_code == 403, (name, url)
    assert put_pref_as(client, name).status_code == 403


def put_pref_as(c: TestClient, name: str) -> Any:
    return c.put(
        f"{BASE}/me/preferences",
        json={"datasetId": DS, "useForComparison": True},
        headers=role(name, actor="p-c"),
    )


def test_a_member_must_say_who_they_are(client: TestClient) -> None:
    response = client.get(f"{BASE}/me/profile?datasetId={DS}", headers=role("member"))
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "TSTE_ACTOR_REQUIRED"


def test_an_actor_who_is_not_in_the_dataset_gets_nothing(client: TestClient) -> None:
    response = client.get(f"{BASE}/me/profile?datasetId={DS}", headers=member("someone-else"))
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "TSTE_PERSON_NOT_FOUND"
    assert client.get(f"{BASE}/me/profile?datasetId=nope", headers=member("p-c")).status_code == 404


def test_each_dataset_keeps_its_own_declarations(client: TestClient) -> None:
    put_pref(client, useForComparison=True)
    response = client.get(f"{BASE}/me/profile?datasetId=demo-extended", headers=member("p-c"))
    assert response.status_code == 404


def test_the_profile_shows_only_my_own_data(client: TestClient) -> None:
    profile = get_profile(client, "p-b")
    assert profile["personId"] == "p-b"
    assert {o["offer"]["expertPersonId"] for o in profile["offers"]} == {"p-b"}
    assert profile["preference"] is None
    assert AI_DESIGN in profile["skillOptions"]
    text = json.dumps(get_profile(client, "p-c"), ensure_ascii=False)
    assert "Bさん" not in text and "Dさん" not in text


# ---- preferences: disclose, withdraw, expire (AT-07, FR-015/057) -------------------------------


def test_the_seed_preference_is_shown_and_in_effect(client: TestClient) -> None:
    profile = get_profile(client)
    assert profile["preferenceInEffect"] is True
    assert profile["preference"]["stretchSkillIds"] == [AI_DESIGN]


def test_not_disclosing_never_blocks_a_scenario(client: TestClient) -> None:
    """AT-07: hiding everything still gives neutral scenarios, and says why Growth is absent."""
    assert put_pref(client, useForComparison=False, stretchSkillIds=[AI_DESIGN]).status_code == 200
    run = new_run(client)
    assert run["run"]["scenarios"]
    assert "growth" not in purposes(run)
    assert unavailable(run)["growth"] == "NO_CONSENTED_PREFERENCE"
    assert get_profile(client)["preferenceInEffect"] is False


def test_withdrawing_stops_use_from_the_next_run_and_shows_in_the_diff(client: TestClient) -> None:
    before = new_run(client)
    assert "growth" in purposes(before)
    revoked = client.post(
        f"{BASE}/me/preferences/revoke", json={"datasetId": DS}, headers=member("p-c")
    )
    assert revoked.status_code == 200
    assert revoked.json()["preferenceInEffect"] is False
    assert revoked.json()["preference"]["revoked"] is True

    after = new_run(client)
    assert "growth" not in purposes(after)
    assert unavailable(after)["growth"] == "NO_CONSENTED_PREFERENCE"

    recomputed = client.post(
        f"{BASE}/scenarios/{before['runId']}/recompute", json={}, headers=role("pl")
    ).json()
    growth = next(c for c in recomputed["diff"]["purposes"] if c["purpose"] == "growth")
    assert growth["status"] == "disappeared"


def test_disclosing_again_brings_the_scenario_back(client: TestClient) -> None:
    client.post(f"{BASE}/me/preferences/revoke", json={"datasetId": DS}, headers=member("p-c"))
    assert "growth" not in purposes(new_run(client))
    assert put_pref(client, useForComparison=True, stretchSkillIds=[AI_DESIGN]).status_code == 200
    assert "growth" in purposes(new_run(client))
    assert get_profile(client)["preference"]["revoked"] is False


def test_an_expired_disclosure_is_not_used(client: TestClient) -> None:
    put_pref(client, useForComparison=True, stretchSkillIds=[AI_DESIGN], expiresAt="2026-11-09")
    assert "growth" in purposes(new_run(client))  # still valid on the data date
    # The data date is 2026-11-09, so an earlier date is refused outright.
    past = put_pref(client, useForComparison=True, expiresAt="2026-11-08")
    assert past.status_code == 422


def test_each_run_keeps_the_declarations_it_was_made_with(client: TestClient) -> None:
    first = new_run(client)
    client.post(f"{BASE}/me/preferences/revoke", json={"datasetId": DS}, headers=member("p-c"))
    second = new_run(client)
    assert first["personInputs"]["preferences"] == []
    assert second["personInputs"]["preferences"][0]["revoked"] is True
    assert "growth" in purposes(
        client.get(f"{BASE}/scenarios/{first['runId']}", headers=role("pl")).json()
    )


@pytest.mark.parametrize(
    "fields",
    [
        {"stretchSkillIds": ["TEC-NOPE"]},
        {"stretchSkillIds": ["lowercase"]},
        {"careerGoals": ["a", "b", "c", "d", "e", "f"]},
        {"careerGoals": [""]},
        {"reviewTouchpointsPerWeek": 99},
        {"collaborationNeeds": ["tends_to_be_difficult"]},
        {"personalityNote": "x"},
    ],
)
def test_invalid_preferences_are_rejected(client: TestClient, fields: dict[str, Any]) -> None:
    assert put_pref(client, **fields).status_code == 422


def test_what_a_person_writes_never_reaches_anyone_else(client: TestClient) -> None:
    """HC-T3/T6: free text stays with the person; the engine and other roles never see it."""
    put_pref(client, useForComparison=True, careerGoals=[SECRET], stretchSkillIds=[AI_DESIGN])
    run = new_run(client)
    sc = scenario(run, "growth")
    decide(client, run["runId"], {"kind": "recommend", "scenarioId": sc["scenarioId"]})
    seen = [
        run,
        client.get(f"{BASE}/scenarios/{run['runId']}", headers=role("pl")).json(),
        client.get(f"{BASE}/scenarios/{run['runId']}/decisions", headers=role("staffing")).json(),
        client.get(f"{BASE}/datasets/{DS}/export?format=json", headers=role("pl")).text,
        client.get(f"{BASE}/audit?limit=200", headers=role("admin")).json(),
    ]
    blob = json.dumps(seen[:3] + [seen[4]], ensure_ascii=False) + str(seen[3])
    assert SECRET not in blob
    assert SECRET in json.dumps(get_profile(client), ensure_ascii=False)


def test_a_stored_run_carries_nothing_that_was_not_disclosed(client: TestClient) -> None:
    """The run's snapshot is what PL/Staffing can fetch: undisclosed content must not be in it."""
    put_pref(
        client,
        useForComparison=False,
        careerGoals=[SECRET],
        stretchSkillIds=[AI_DESIGN],
        collaborationNeeds=["sync_meeting_needed"],
        reviewTouchpointsPerWeek=3,
    )
    (undisclosed,) = new_run(client)["personInputs"]["preferences"]
    assert undisclosed["disclosureScope"] == []
    assert undisclosed["stretchSkillIds"] == []
    assert undisclosed["collaborationNeeds"] == []
    assert undisclosed["careerGoals"] == []
    assert undisclosed["reviewTouchpointsPerWeek"] is None

    put_pref(client, useForComparison=True, careerGoals=[SECRET], stretchSkillIds=[AI_DESIGN])
    (disclosed,) = new_run(client)["personInputs"]["preferences"]
    assert disclosed["stretchSkillIds"] == [AI_DESIGN]  # disclosed for comparison
    assert disclosed["careerGoals"] == []  # free text is never needed by the engine

    client.post(f"{BASE}/me/preferences/revoke", json={"datasetId": DS}, headers=member("p-c"))
    (withdrawn,) = new_run(client)["personInputs"]["preferences"]
    assert withdrawn["revoked"] is True
    assert withdrawn["stretchSkillIds"] == [] and withdrawn["careerGoals"] == []


# ---- support offers -----------------------------------------------------------------------------


def offer_body(**fields: Any) -> dict[str, Any]:
    return {
        "datasetId": DS,
        "skillIds": [AI_DESIGN],
        "supportType": "review",
        "maxHoursPerWeek": 3,
        **fields,
    }


def test_an_expert_can_register_change_and_withdraw_an_offer(client: TestClient) -> None:
    created = client.post(f"{BASE}/me/support-offers", json=offer_body(), headers=member("p-b"))
    assert created.status_code == 201
    offers = created.json()["offers"]
    mine = next(o for o in offers if o["offer"]["skillIds"] == [AI_DESIGN])
    assert mine["inEffect"] is True
    offer_id = mine["offer"]["offerId"]
    assert offer_id.startswith("offer-p-b-")

    changed = client.put(
        f"{BASE}/me/support-offers/{offer_id}",
        json=offer_body(maxHoursPerWeek=1.5),
        headers=member("p-b"),
    )
    assert changed.status_code == 200
    updated = next(o for o in changed.json()["offers"] if o["offer"]["offerId"] == offer_id)
    assert updated["offer"]["maxHoursPerWeek"] == 1.5

    revoked = client.post(
        f"{BASE}/me/support-offers/{offer_id}/revoke", json={"datasetId": DS}, headers=member("p-b")
    ).json()
    assert (
        next(o for o in revoked["offers"] if o["offer"]["offerId"] == offer_id)["inEffect"] is False
    )


def test_nobody_can_touch_someone_elses_offer(client: TestClient) -> None:
    url = f"{BASE}/me/support-offers/{AI_OFFER}"
    assert client.put(url, json=offer_body(), headers=member("p-c")).status_code == 404
    assert (
        client.post(f"{url}/revoke", json={"datasetId": DS}, headers=member("p-c")).status_code
        == 404
    )
    assert client.put(url, json=offer_body(), headers=member("p-a")).status_code == 200


@pytest.mark.parametrize(
    "fields",
    [
        {"skillIds": []},
        {"skillIds": ["TEC-NOPE"]},
        {"maxHoursPerWeek": 0},
        {"maxHoursPerWeek": 50},
        {"supportType": "boss"},
        {"expiresAt": "2020-01-01"},
    ],
)
def test_invalid_offers_are_rejected(client: TestClient, fields: dict[str, Any]) -> None:
    response = client.post(
        f"{BASE}/me/support-offers", json=offer_body(**fields), headers=member("p-b")
    )
    assert response.status_code == 422


def test_withdrawing_the_only_review_offer_removes_the_growth_scenario(client: TestClient) -> None:
    assert "growth" in purposes(new_run(client))
    client.post(
        f"{BASE}/me/support-offers/{AI_OFFER}/revoke", json={"datasetId": DS}, headers=member("p-a")
    )
    run = new_run(client)
    assert "growth" not in purposes(run)
    assert unavailable(run)["growth"] == "MENTOR_UNAVAILABLE"


# ---- support requests and their acceptance (AT-11) --------------------------------------------


def send(
    c: TestClient,
    run_id: str,
    hours: float = 2,
    role_id: str = "role-ai-design",
    offer: str = AI_OFFER,
    who: str = "pl",
) -> Any:
    return c.post(
        f"{BASE}/scenarios/{run_id}/support-requests",
        json={"offerId": offer, "roleId": role_id, "hoursPerWeek": hours},
        headers=role(who),
    )


def answer(c: TestClient, request_id: str, response: str, who: str = "p-a") -> Any:
    return c.post(
        f"{BASE}/me/support-requests/{request_id}/answer",
        json={"response": response},
        headers=member(who),
    )


def test_support_counts_only_after_the_expert_accepts(client: TestClient) -> None:
    run = new_run(client)
    sent = send(client, run["runId"])
    assert sent.status_code == 201
    request_id = sent.json()["requestId"]
    assert sent.json()["acceptanceStatus"] == "pending"

    pending = stretch_scenario(new_run(client))
    assert pending["metrics"]["supportHoursConfirmed"] == 0
    assert pending["metrics"]["supportHoursPending"] > 0
    assert any(r["acceptanceStatus"] == "pending" for r in pending["supportPlan"])
    assert pending["evaluation"]["feasibility"] != "feasible"

    accepted = answer(client, request_id, "accept")
    assert accepted.status_code == 200
    assert accepted.json()["acceptanceStatus"] == "accepted"

    confirmed = stretch_scenario(new_run(client))
    assert confirmed["metrics"]["supportHoursConfirmed"] == 2
    assert any(r["acceptanceStatus"] == "accepted" for r in confirmed["supportPlan"])
    skill = next(
        r for r in confirmed["evaluation"]["results"] if r["constraintId"].endswith(AI_DESIGN)
    )
    assert skill["status"] == "passed"


def test_a_declined_request_frees_the_hours_and_changes_nothing_else(client: TestClient) -> None:
    run = new_run(client)
    request_id = send(client, run["runId"], hours=3).json()["requestId"]
    assert send(client, run["runId"], hours=1, role_id="role-qa").status_code == 422
    assert answer(client, request_id, "decline").json()["acceptanceStatus"] == "declined"
    assert send(client, run["runId"], hours=3).status_code == 201
    after = stretch_scenario(new_run(client))
    assert after["metrics"]["supportHoursConfirmed"] == 0


def test_requests_respect_the_experts_declared_limit_and_uniqueness(client: TestClient) -> None:
    run = new_run(client)
    assert send(client, run["runId"], hours=3.5).status_code == 422
    assert send(client, run["runId"], hours=2).status_code == 201
    assert send(client, run["runId"], hours=1).status_code == 422  # same role and expert
    assert send(client, run["runId"], hours=2, role_id="role-qa").status_code == 422  # only 1h left
    assert send(client, run["runId"], hours=1, role_id="role-qa").status_code == 201


@pytest.mark.parametrize(
    "fields",
    [
        {"role_id": "role-ghost"},
        {"offer": "offer-ghost"},
        {"hours": 0},
        {"hours": 21},
    ],
)
def test_invalid_requests_are_rejected(client: TestClient, fields: dict[str, Any]) -> None:
    assert send(client, new_run(client)["runId"], **fields).status_code == 422


def test_a_request_can_not_use_a_withdrawn_offer(client: TestClient) -> None:
    run = new_run(client)
    client.post(
        f"{BASE}/me/support-offers/{AI_OFFER}/revoke", json={"datasetId": DS}, headers=member("p-a")
    )
    assert send(client, run["runId"]).status_code == 422


def test_only_the_expert_can_answer_and_only_once(client: TestClient) -> None:
    request_id = send(client, new_run(client)["runId"]).json()["requestId"]
    assert answer(client, request_id, "accept", who="p-c").status_code == 404
    assert answer(client, request_id, "maybe").status_code == 422
    assert answer(client, request_id, "accept").status_code == 200
    again = answer(client, request_id, "decline")
    assert again.status_code == 422
    assert answer(client, "req-ghost", "accept").status_code == 404
    for name in ("pl", "staffing", "tno_hr", "admin"):
        response = client.post(
            f"{BASE}/me/support-requests/{request_id}/answer",
            json={"response": "accept"},
            headers=role(name, actor="p-a"),
        )
        assert response.status_code == 403


def test_an_offer_withdrawn_before_answering_cannot_be_accepted(client: TestClient) -> None:
    request_id = send(client, new_run(client)["runId"]).json()["requestId"]
    client.post(
        f"{BASE}/me/support-offers/{AI_OFFER}/revoke", json={"datasetId": DS}, headers=member("p-a")
    )
    assert answer(client, request_id, "accept").status_code == 422
    assert answer(client, request_id, "decline").status_code == 200


def test_the_expert_sees_requests_about_their_own_offers_only(client: TestClient) -> None:
    run = new_run(client)
    send(client, run["runId"])
    mine = client.get(f"{BASE}/me/support-requests?datasetId={DS}", headers=member("p-a")).json()
    assert [r["roleTitle"] for r in mine["requests"]] == ["AI設計"]
    assert mine["requests"][0]["hoursPerWeek"] == 2
    assert "pseudonym" not in json.dumps(mine)
    other = client.get(f"{BASE}/me/support-requests?datasetId={DS}", headers=member("p-c")).json()
    assert other["requests"] == []


def test_senders_see_status_by_pseudonym_and_only_for_their_run(client: TestClient) -> None:
    run, other_run = new_run(client), new_run(client)
    send(client, run["runId"])
    listed = client.get(
        f"{BASE}/scenarios/{run['runId']}/support-requests", headers=role("pl")
    ).json()
    assert [(r["expertPseudonym"], r["acceptanceStatus"]) for r in listed["requests"]] == [
        ("Aさん（架空）", "pending")
    ]
    elsewhere = client.get(
        f"{BASE}/scenarios/{other_run['runId']}/support-requests", headers=role("pl")
    ).json()
    assert elsewhere["requests"] == []
    assert send(client, run["runId"], hours=1, role_id="role-qa", who="member").status_code == 403


# ---- recommendations that involve me ---------------------------------------------------------


def test_a_member_sees_only_their_own_part_of_a_recommendation(client: TestClient) -> None:
    run = new_run(client)
    sc = scenario(run, "balanced")
    decide(
        client,
        run["runId"],
        {"kind": "recommend", "scenarioId": sc["scenarioId"], "rationale": SECRET},
    )
    mine = client.get(f"{BASE}/me/decisions?datasetId={DS}", headers=member("p-c")).json()
    (item,) = mine["decisions"]
    assert item["myState"] == "pending"
    assert {r["roleTitle"] for r in item["myRoles"]} == {"顧客調整", "QA"}
    blob = json.dumps(mine, ensure_ascii=False)
    for forbidden in (SECRET, "Aさん", "Bさん", "Dさん", "rationale", "finalAssignments"):
        assert forbidden not in blob
    assert client.get(f"{BASE}/me/decisions?datasetId={DS}", headers=member("p-e")).json() == {
        "decisions": []
    }


def test_a_member_answers_their_recommendation_and_sees_the_state_change(
    client: TestClient,
) -> None:
    run = new_run(client)
    sc = scenario(run, "balanced")
    did = decide(
        client, run["runId"], {"kind": "recommend", "scenarioId": sc["scenarioId"]}
    ).json()["decision"]["decisionId"]
    done = client.post(
        f"{BASE}/decisions/{did}/confirmations", json={"slot": "member:p-c"}, headers=member("p-c")
    )
    assert done.status_code == 200
    (item,) = client.get(f"{BASE}/me/decisions?datasetId={DS}", headers=member("p-c")).json()[
        "decisions"
    ]
    assert item["myState"] == "confirmed"
    assert item["status"] == "awaiting_confirmations"


# ---- my own activity -----------------------------------------------------------------------------


def test_my_activity_lists_only_my_own_actions(client: TestClient) -> None:
    put_pref(client, "p-c", useForComparison=True)
    put_pref(client, "p-d", useForComparison=True)
    client.get(f"{BASE}/scenarios/x", headers=member("p-c"))  # denied
    events = client.get(f"{BASE}/me/activity", headers=member("p-c")).json()["events"]
    assert events
    assert {e["actorId"] for e in events} == {"p-c"}
    assert {"save_preference", "view_run"} <= {e["detail"] or e["action"] for e in events}
    assert any(e["outcome"] == "denied" for e in events)
    assert client.get(f"{BASE}/me/activity?limit=0", headers=member("p-c")).status_code == 422


def test_personal_actions_are_audited_without_their_content(client: TestClient) -> None:
    put_pref(client, useForComparison=True, careerGoals=[SECRET])
    send(client, new_run(client)["runId"])
    events = client.get(f"{BASE}/audit?limit=200", headers=role("admin")).json()["events"]
    details = {e["detail"] for e in events}
    assert {"save_preference", "send_request"} <= details
    assert SECRET not in json.dumps(events, ensure_ascii=False)


def test_production_requires_a_role_on_the_personal_screens() -> None:
    prod = next(make_client(__import__("app.settings", fromlist=["x"]).ApiEnvironment.PRODUCTION))
    assert prod.get(f"{BASE}/me/profile?datasetId={DS}").status_code == 401
    forged = prod.get(f"{BASE}/me/profile?datasetId={DS}", headers=member("p-a"))
    assert forged.status_code == 401
    assert forged.json()["error"]["code"] == "TSTE_AUTH_NOT_CONFIGURED"
