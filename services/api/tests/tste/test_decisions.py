"""TSTE-006: roles, audit trail, decisions, confirmations, overrides."""

import json
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.infrastructure.database import Base
from app.main import create_app
from app.settings import ApiEnvironment, ApiSettings
from app.tste.domain.governance import PERMISSIONS, Action, TsteRole

BASE = "/api/v1/tste"
SECRET = "個人的な事情のメモ-秘密"


def make_client(environment: ApiEnvironment) -> Iterator[TestClient]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    app = create_app(
        settings=ApiSettings(environment=environment),
        session_factory=sessionmaker(engine, expire_on_commit=False),
    )
    with TestClient(app) as test_client:
        yield test_client
    engine.dispose()


@pytest.fixture
def client() -> Iterator[TestClient]:
    yield from make_client(ApiEnvironment.TEST)


def role(name: str, actor: str | None = None) -> dict[str, str]:
    headers = {"X-TSTE-Role": name}
    if actor:
        headers["X-TSTE-Actor"] = actor
    return headers


def new_run(client: TestClient) -> dict[str, Any]:
    response = client.post(f"{BASE}/datasets/demo-five/scenarios", json={}, headers=role("pl"))
    assert response.status_code == 201
    body: dict[str, Any] = response.json()
    return body


def scenario(run: dict[str, Any], purpose: str) -> dict[str, Any]:
    return next(s for s in run["run"]["scenarios"] if purpose in s["purposes"])


def decide(client: TestClient, run_id: str, body: dict[str, Any], who: str = "pl") -> Any:
    return client.post(f"{BASE}/scenarios/{run_id}/decisions", json=body, headers=role(who))


def audit(client: TestClient) -> list[dict[str, Any]]:
    response = client.get(f"{BASE}/audit?limit=200", headers=role("admin"))
    assert response.status_code == 200
    events: list[dict[str, Any]] = response.json()["events"]
    return events


# ---- roles and least privilege (FR-056, AT-14) -------------------------------------------------

ENDPOINTS: dict[Action, tuple[str, str, dict[str, Any] | None]] = {
    Action.VIEW_DATASETS: ("GET", f"{BASE}/datasets", None),
    Action.VIEW_PROJECT: ("GET", f"{BASE}/datasets/demo-five/overview", None),
    Action.EXPORT_DATA: ("GET", f"{BASE}/datasets/demo-five/export?format=json", None),
    Action.RUN_SCENARIOS: ("POST", f"{BASE}/datasets/demo-five/scenarios", {}),
    Action.VIEW_AUDIT: ("GET", f"{BASE}/audit", None),
    Action.VIEW_KPI: ("GET", f"{BASE}/datasets/demo-five/kpi", None),
}


@pytest.mark.parametrize("role_name", [r.value for r in TsteRole])
@pytest.mark.parametrize("action", list(ENDPOINTS))
def test_each_role_gets_exactly_the_permitted_responses(
    client: TestClient, role_name: str, action: Action
) -> None:
    method, url, body = ENDPOINTS[action]
    response = client.request(method, url, json=body, headers=role(role_name))
    expected_ok = action in PERMISSIONS[TsteRole(role_name)]
    assert (response.status_code < 300) is expected_ok, (role_name, action, response.status_code)
    if not expected_ok:
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "TSTE_FORBIDDEN"


def test_run_level_endpoints_follow_the_permission_matrix(client: TestClient) -> None:
    run = new_run(client)
    rid = run["runId"]
    probes: dict[Action, Callable[[dict[str, str]], Any]] = {
        Action.VIEW_RUN: lambda h: client.get(f"{BASE}/scenarios/{rid}", headers=h),
        Action.VIEW_DECISIONS: lambda h: client.get(f"{BASE}/scenarios/{rid}/decisions", headers=h),
        Action.RUN_SCENARIOS: lambda h: client.post(
            f"{BASE}/scenarios/{rid}/recompute", json={}, headers=h
        ),
    }
    for action, call in probes.items():
        for r in TsteRole:
            status = call(role(r.value)).status_code
            assert (status < 300) is (action in PERMISSIONS[r]), (r, action, status)


def test_individual_level_data_never_reaches_hr_admin_or_members(client: TestClient) -> None:
    run = new_run(client)
    for name in ("tno_hr", "admin", "member"):
        assert client.get(f"{BASE}/scenarios/{run['runId']}", headers=role(name)).status_code == 403
        assert (
            client.get(f"{BASE}/datasets/demo-five/export", headers=role(name)).status_code == 403
        )
    overview = client.get(f"{BASE}/datasets/demo-five/overview", headers=role("tno_hr")).json()
    assert "persons" not in overview and "evidence" not in overview


def test_missing_role_defaults_to_pl_outside_production(client: TestClient) -> None:
    assert client.get(f"{BASE}/datasets").status_code == 200


@pytest.mark.parametrize(
    "headers",
    [{}, role("pl"), role("admin"), role("member", actor="p-a"), role("ceo"), role("")],
)
def test_production_stays_closed_whatever_role_a_caller_claims(headers: dict[str, str]) -> None:
    prod = next(make_client(ApiEnvironment.PRODUCTION))
    for url in (f"{BASE}/datasets", f"{BASE}/audit", f"{BASE}/datasets/demo-five/kpi"):
        response = prod.get(url, headers=headers)
        assert response.status_code == 401, url
        assert response.json()["error"]["code"] == "TSTE_AUTH_NOT_CONFIGURED"


@pytest.mark.parametrize("headers", [role("ceo"), role("pl", actor="bad actor!"), role("")])
def test_invalid_role_or_actor_is_rejected(client: TestClient, headers: dict[str, str]) -> None:
    response = client.get(f"{BASE}/datasets", headers=headers)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "TSTE_ROLE_INVALID"


# ---- audit trail (NFR-07) -----------------------------------------------------------------


def test_denied_attempts_are_audited_with_the_actor(client: TestClient) -> None:
    run = new_run(client)
    client.get(f"{BASE}/scenarios/{run['runId']}", headers=role("member", actor="p-c"))
    denied = [e for e in audit(client) if e["outcome"] == "denied"]
    assert len(denied) == 1
    assert (denied[0]["actorRole"], denied[0]["actorId"], denied[0]["action"]) == (
        "member",
        "p-c",
        "view_run",
    )
    assert denied[0]["runId"] == run["runId"]


def test_runs_views_and_exports_are_audited(client: TestClient) -> None:
    run = new_run(client)
    client.get(f"{BASE}/scenarios/{run['runId']}", headers=role("staffing", actor="s-1"))
    client.get(f"{BASE}/datasets/demo-five/export?format=roles_csv", headers=role("pl"))
    client.post(f"{BASE}/scenarios/{run['runId']}/recompute", json={}, headers=role("pl"))
    seen = {(e["action"], e["outcome"]) for e in audit(client)}
    assert {
        ("run_scenarios", "allowed"),
        ("view_run", "allowed"),
        ("export_data", "allowed"),
    } <= seen
    details = {e["detail"] for e in audit(client)}
    assert {"generate", "recompute", "format:roles_csv"} <= details


def test_every_audit_event_is_structured_and_has_no_free_text(client: TestClient) -> None:
    run = new_run(client)
    sc = scenario(run, "balanced")
    decide(client, run["runId"], {"kind": "hold", "rationale": SECRET})
    decide(
        client,
        run["runId"],
        {"kind": "recommend", "scenarioId": sc["scenarioId"], "rationale": SECRET},
    )
    events = audit(client)
    assert events
    assert SECRET not in json.dumps(events, ensure_ascii=False)
    allowed_keys = {
        "eventId", "occurredAt", "actorRole", "actorId", "action",
        "outcome", "runId", "targetId", "detail",
    }  # fmt: skip
    assert all(set(e) == allowed_keys for e in events)


def test_audit_log_is_newest_first_and_limited(client: TestClient) -> None:
    for _ in range(3):
        client.get(f"{BASE}/datasets", headers=role("pl"))
    events = client.get(f"{BASE}/audit?limit=2", headers=role("admin")).json()["events"]
    assert len(events) == 2
    assert events[0]["occurredAt"] >= events[1]["occurredAt"]
    assert client.get(f"{BASE}/audit?limit=0", headers=role("admin")).status_code == 422


def test_reading_the_audit_log_is_itself_audited(client: TestClient) -> None:
    audit(client)
    assert any(e["action"] == "view_audit" for e in audit(client))


# ---- decisions (FR-050, FR-051) ------------------------------------------------------------


def test_recommendation_waits_for_every_required_confirmation(client: TestClient) -> None:
    """FR-051: not agreed until PL, Staffing and each assigned member have confirmed."""
    run = new_run(client)
    sc = scenario(run, "balanced")
    created = decide(client, run["runId"], {"kind": "recommend", "scenarioId": sc["scenarioId"]})
    assert created.status_code == 201
    view = created.json()
    members = sorted({a["personId"] for a in sc["proposal"]["assignments"]})
    assert [s["slot"] for s in view["slots"]] == [
        "pl",
        "staffing",
        *[f"member:{m}" for m in members],
    ]
    assert view["status"] == "awaiting_confirmations"
    states = {s["slot"]: s["state"] for s in view["slots"]}
    assert states["pl"] == "confirmed"
    assert states["staffing"] == "pending"
    assert view["noExternalWrite"] is True

    did = view["decision"]["decisionId"]
    staffing = client.post(
        f"{BASE}/decisions/{did}/confirmations", json={"slot": "staffing"}, headers=role("staffing")
    ).json()
    assert staffing["status"] == "awaiting_confirmations"
    for index, m in enumerate(members):
        out = client.post(
            f"{BASE}/decisions/{did}/confirmations",
            json={"slot": f"member:{m}"},
            headers=role("member", actor=m),
        ).json()
        expected = "agreed_on_record" if index == len(members) - 1 else "awaiting_confirmations"
        assert out["status"] == expected
    assert all(s["state"] == "confirmed" for s in out["slots"])


def test_a_decline_blocks_agreement_and_the_latest_answer_wins(client: TestClient) -> None:
    run = new_run(client)
    sc = scenario(run, "balanced")
    view = decide(
        client, run["runId"], {"kind": "recommend", "scenarioId": sc["scenarioId"]}
    ).json()
    did = view["decision"]["decisionId"]
    declined = client.post(
        f"{BASE}/decisions/{did}/confirmations",
        json={"slot": "staffing", "response": "decline"},
        headers=role("staffing"),
    ).json()
    assert declined["status"] == "declined"
    again = client.post(
        f"{BASE}/decisions/{did}/confirmations", json={"slot": "staffing"}, headers=role("staffing")
    ).json()
    assert again["status"] == "awaiting_confirmations"


def test_a_role_can_only_answer_its_own_slot(client: TestClient) -> None:
    run = new_run(client)
    sc = scenario(run, "balanced")
    did = decide(
        client, run["runId"], {"kind": "recommend", "scenarioId": sc["scenarioId"]}
    ).json()["decision"]["decisionId"]
    url = f"{BASE}/decisions/{did}/confirmations"
    assert client.post(url, json={"slot": "pl"}, headers=role("staffing")).status_code == 422
    assert client.post(url, json={"slot": "member:p-a"}, headers=role("pl")).status_code == 422
    assert (
        client.post(url, json={"slot": "member:nobody"}, headers=role("member")).status_code == 422
    )
    assert client.post(url, json={"slot": "staffing"}, headers=role("tno_hr")).status_code == 403
    assert client.post(url, json={"slot": "bogus"}, headers=role("staffing")).status_code == 422


def test_a_member_can_only_answer_for_themselves(client: TestClient) -> None:
    run = new_run(client)
    sc = scenario(run, "balanced")
    did = decide(
        client, run["runId"], {"kind": "recommend", "scenarioId": sc["scenarioId"]}
    ).json()["decision"]["decisionId"]
    url = f"{BASE}/decisions/{did}/confirmations"
    assert client.post(url, json={"slot": "member:p-a"}, headers=role("member")).status_code == 422
    other = client.post(url, json={"slot": "member:p-a"}, headers=role("member", actor="p-c"))
    assert other.status_code == 422
    own = client.post(url, json={"slot": "member:p-a"}, headers=role("member", actor="p-a"))
    assert own.status_code == 200


def test_confirmations_are_kept_not_overwritten(client: TestClient) -> None:
    run = new_run(client)
    sc = scenario(run, "balanced")
    did = decide(
        client, run["runId"], {"kind": "recommend", "scenarioId": sc["scenarioId"]}
    ).json()["decision"]["decisionId"]
    for response in ("decline", "confirm"):
        client.post(
            f"{BASE}/decisions/{did}/confirmations",
            json={"slot": "staffing", "response": response},
            headers=role("staffing"),
        )
    confirm_events = [
        e for e in audit(client) if e["action"] == "confirm_decision" and e["targetId"] == did
    ]
    assert [e["detail"] for e in confirm_events] == ["confirm:staffing", "decline:staffing"]


def test_hold_reject_and_request_change_need_a_reason_and_need_no_confirmations(
    client: TestClient,
) -> None:
    run = new_run(client)
    for kind in ("hold", "reject", "request_change"):
        assert decide(client, run["runId"], {"kind": kind}).status_code == 422
        ok = decide(client, run["runId"], {"kind": kind, "rationale": "顧客要件の確認待ち"})
        assert ok.status_code == 201
        body = ok.json()
        assert (body["status"], body["slots"]) == ("recorded", [])
        assert body["decision"]["decidedByRole"] == "pl"


def test_a_recommendation_must_name_a_real_scenario(client: TestClient) -> None:
    run = new_run(client)
    assert decide(client, run["runId"], {"kind": "recommend"}).status_code == 422
    unknown = decide(client, run["runId"], {"kind": "recommend", "scenarioId": "S-NOPE"})
    assert unknown.status_code == 422
    assert decide(client, "run-missing", {"kind": "hold", "rationale": "x"}).status_code == 404


def test_only_a_recommendation_may_carry_a_changed_team(client: TestClient) -> None:
    run = new_run(client)
    response = decide(
        client,
        run["runId"],
        {
            "kind": "hold",
            "rationale": "x",
            "assignments": [{"roleId": "role-qa", "personId": "p-c"}],
        },
    )
    assert response.status_code == 422


def test_members_and_hr_cannot_record_decisions(client: TestClient) -> None:
    run = new_run(client)
    for name in ("member", "tno_hr", "admin"):
        response = decide(client, run["runId"], {"kind": "hold", "rationale": "x"}, who=name)
        assert response.status_code == 403
    assert client.get(f"{BASE}/scenarios/{run['runId']}/decisions", headers=role("pl")).json() == {
        "decisions": []
    }


def test_decisions_are_listed_in_order_with_who_and_when(client: TestClient) -> None:
    run = new_run(client)
    decide(client, run["runId"], {"kind": "hold", "rationale": "一旦保留"}, who="staffing")
    decide(client, run["runId"], {"kind": "reject", "rationale": "条件が合わない"}, who="pl")
    items = client.get(f"{BASE}/scenarios/{run['runId']}/decisions", headers=role("pl")).json()[
        "decisions"
    ]
    assert [(i["decision"]["kind"], i["decision"]["decidedByRole"]) for i in items] == [
        ("hold", "staffing"),
        ("reject", "pl"),
    ]
    assert all(
        i["decision"]["snapshotHash"] == run["run"]["metadata"]["snapshotHash"] for i in items
    )
    assert all(i["decision"]["createdAt"] for i in items)


def test_open_conditions_stay_visible_even_after_everyone_agrees(client: TestClient) -> None:
    run = new_run(client)
    sc = scenario(run, "balanced")
    view = decide(
        client, run["runId"], {"kind": "recommend", "scenarioId": sc["scenarioId"]}
    ).json()
    assert view["hasOpenConditions"] is True
    assert view["decision"]["openConditions"]
    assert view["decision"]["feasibilityAtDecision"] != "feasible"


# ---- override (FR-052, AT-15) ----------------------------------------------------------------


def edited_team(sc: dict[str, Any], role_id: str, person_id: str) -> list[dict[str, Any]]:
    return [
        {
            "roleId": a["roleId"],
            "personId": person_id if a["roleId"] == role_id else a["personId"],
            "isStretch": a["isStretch"],
        }
        for a in sc["proposal"]["assignments"]
    ]


def test_override_stores_the_diff_and_requires_a_reason(client: TestClient) -> None:
    run = new_run(client)
    sc = scenario(run, "balanced")
    team = edited_team(sc, "role-knowledge", "p-e")
    body = {"kind": "recommend", "scenarioId": sc["scenarioId"], "assignments": team}

    assert decide(client, run["runId"], body).status_code == 422  # no reason

    ok = decide(client, run["runId"], {**body, "rationale": "Eさんの育成機会を優先した"})
    assert ok.status_code == 201
    override = ok.json()["decision"]["override"]
    assert override["changes"] == [
        {"roleId": "role-knowledge", "beforePersonId": "p-b", "afterPersonId": "p-e"}
    ]
    assert override["before"] != override["after"]
    assert ok.json()["decision"]["rationale"] == "Eさんの育成機会を優先した"
    assert "member:p-e" in [s["slot"] for s in ok.json()["slots"]]
    assert "member:p-b" not in [s["slot"] for s in ok.json()["slots"]]
    assert any(e["detail"] == "override" for e in audit(client))


def test_an_unchanged_team_is_not_an_override(client: TestClient) -> None:
    run = new_run(client)
    sc = scenario(run, "balanced")
    same = edited_team(sc, "role-knowledge", "p-b")
    view = decide(
        client,
        run["runId"],
        {"kind": "recommend", "scenarioId": sc["scenarioId"], "assignments": same},
    ).json()
    assert view["decision"]["override"] is None


def test_an_override_that_breaks_required_conditions_is_refused_and_not_stored(
    client: TestClient,
) -> None:
    """HC-T4: a hard violation can never be recorded as a recommendation."""
    run = new_run(client)
    sc = scenario(run, "balanced")
    overloaded = edited_team(sc, "role-customer", "p-a")  # p-a already carries AI design
    response = decide(
        client,
        run["runId"],
        {
            "kind": "recommend",
            "scenarioId": sc["scenarioId"],
            "assignments": overloaded,
            "rationale": "どうしても",
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "TSTE_DECISION_BLOCKED"
    listed = client.get(f"{BASE}/scenarios/{run['runId']}/decisions", headers=role("pl")).json()
    assert listed["decisions"] == []


# ---- Shadow Mode (HC-T5, FR-054) ----------------------------------------------------------------


def test_no_route_can_write_to_staffing_or_confirm_a_placement(client: TestClient) -> None:
    posts = {
        path
        for path, item in client.app.openapi()["paths"].items()  # type: ignore[attr-defined]
        if path.startswith(f"{BASE}/") and "post" in item
    }
    assert posts == {
        f"{BASE}/datasets/{{dataset_id}}/scenarios",
        f"{BASE}/scenarios/{{run_id}}/recompute",
        f"{BASE}/scenarios/{{run_id}}/evaluate-team",
        f"{BASE}/scenarios/{{run_id}}/decisions",
        f"{BASE}/decisions/{{decision_id}}/confirmations",
        f"{BASE}/scenarios/{{run_id}}/support-requests",
        f"{BASE}/me/preferences/revoke",
        f"{BASE}/me/support-offers",
        f"{BASE}/me/support-offers/{{offer_id}}/revoke",
        f"{BASE}/me/support-requests/{{request_id}}/answer",
        # UI-27: the sender takes their own request back. It writes nowhere outside TSTE.
        f"{BASE}/scenarios/{{run_id}}/support-requests/{{request_id}}/withdraw",
        # ADR-024 Q-5: the person takes back their own acceptance. TSTE only, like the above.
        f"{BASE}/me/support-requests/{{request_id}}/revoke",
    }
    forbidden = ("assign", "placement", "commit", "staffing", "publish", "approve")
    paths = [p for p in client.app.openapi()["paths"] if p.startswith(BASE)]  # type: ignore[attr-defined]
    assert not [p for p in paths if any(word in p for word in forbidden)]


def test_decision_requests_reject_unknown_fields(client: TestClient) -> None:
    run = new_run(client)
    response = decide(client, run["runId"], {"kind": "hold", "rationale": "x", "applyToHr": True})
    assert response.status_code == 422
