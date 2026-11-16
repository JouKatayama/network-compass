from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.infrastructure.database import Base
from app.main import create_app
from app.settings import ApiEnvironment, ApiSettings
from tests.tste.test_schema_forbidden_fields import FORBIDDEN_TOKENS, tokens


@pytest.fixture
def client() -> Iterator[TestClient]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    app = create_app(
        settings=ApiSettings(environment=ApiEnvironment.TEST),
        session_factory=sessionmaker(engine, expire_on_commit=False),
    )
    with TestClient(app) as test_client:
        yield test_client
    engine.dispose()


def keys(value: object) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in keys(v)}
    if isinstance(value, list):
        return {k for v in value for k in keys(v)}
    return set()


def test_lists_fictitious_datasets(client: TestClient) -> None:
    body = client.get("/api/v1/tste/datasets").json()
    ids = {d["datasetId"] for d in body["datasets"]}
    assert ids == {"demo-five", "demo-extended"}
    assert all(d["isFictitious"] for d in body["datasets"])


def test_overview_exposes_roles_and_hard_rules(client: TestClient) -> None:
    body = client.get("/api/v1/tste/datasets/demo-five/overview").json()
    assert body["dataset"]["roleCount"] == 5
    ai = next(r for r in body["roles"] if r["roleId"] == "role-ai-design")
    assert ai["hardRules"][0]["requiresApproval"] is True
    assert ai["allowsStretch"] is True
    assert ai["requiredSkills"][0]["minEvidenceLevel"] == "L3"


def test_unknown_dataset_is_404_with_error_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/tste/datasets/nope/overview")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "TSTE_DATASET_NOT_FOUND"
    assert client.post("/api/v1/tste/datasets/nope/scenarios").status_code == 404


def test_run_is_created_stored_and_retrievable(client: TestClient) -> None:
    created = client.post("/api/v1/tste/datasets/demo-five/scenarios", json={"seed": 3})
    assert created.status_code == 201
    body = created.json()
    assert body["run"]["metadata"]["seed"] == 3
    assert body["run"]["scenarios"]
    assert body["run"]["operatingImprovement"]["actions"]
    fetched = client.get(f"/api/v1/tste/scenarios/{body['runId']}")
    assert fetched.status_code == 200
    assert fetched.json() == body


def test_run_with_default_body_works(client: TestClient) -> None:
    assert client.post("/api/v1/tste/datasets/demo-extended/scenarios").status_code == 201


def test_unknown_run_is_404(client: TestClient) -> None:
    response = client.get("/api/v1/tste/scenarios/run-missing")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "TSTE_RUN_NOT_FOUND"


def test_negative_seed_is_rejected(client: TestClient) -> None:
    assert (
        client.post("/api/v1/tste/datasets/demo-five/scenarios", json={"seed": -1}).status_code
        == 422
    )


def test_same_seed_gives_the_same_snapshot_and_scenarios(client: TestClient) -> None:
    first = client.post("/api/v1/tste/datasets/demo-five/scenarios", json={"seed": 1}).json()
    second = client.post("/api/v1/tste/datasets/demo-five/scenarios", json={"seed": 1}).json()
    assert first["runId"] != second["runId"]
    assert first["run"]["metadata"]["snapshotHash"] == second["run"]["metadata"]["snapshotHash"]
    assert first["run"]["scenarios"] == second["run"]["scenarios"]


def test_responses_carry_no_person_scores_rankings_or_relationship_fields(
    client: TestClient,
) -> None:
    """HC-T1 / HC-T2 on the real wire format."""
    run = client.post("/api/v1/tste/datasets/demo-five/scenarios").json()
    overview = client.get("/api/v1/tste/datasets/demo-five/overview").json()
    for payload in (run, overview):
        assert {k for k in keys(payload) if tokens(k) & FORBIDDEN_TOKENS} == set()


def test_run_view_exposes_only_pseudonym_and_role_for_people(client: TestClient) -> None:
    run = client.post("/api/v1/tste/datasets/demo-five/scenarios").json()
    assert {tuple(sorted(p)) for p in run["people"]} == {("currentRole", "personId", "pseudonym")}


def test_support_plan_is_pending_and_not_counted_as_confirmed(client: TestClient) -> None:
    run = client.post("/api/v1/tste/datasets/demo-five/scenarios").json()
    growth = next(s for s in run["run"]["scenarios"] if "growth" in s["purposes"])
    assert growth["supportPlan"]
    assert {r["acceptanceStatus"] for r in growth["supportPlan"]} == {"pending"}
    assert growth["metrics"]["supportHoursConfirmed"] == 0
    assert growth["evaluation"]["feasibility"] != "feasible"


@pytest.mark.parametrize(
    ("fmt", "media", "marker"),
    [
        ("json", "application/json", '"projects"'),
        ("roles_csv", "text/csv", "role_id,project_id"),
        ("evidence_csv", "text/csv", "evidence_id,person_id"),
    ],
)
def test_export_formats(client: TestClient, fmt: str, media: str, marker: str) -> None:
    response = client.get(f"/api/v1/tste/datasets/demo-five/export?format={fmt}")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith(media)
    assert "attachment" in response.headers["content-disposition"]
    assert marker in response.text


def test_export_never_includes_person_preferences(client: TestClient) -> None:
    """HC-T6: disclosed or not, career goals and wishes are not part of any export."""
    exported = client.get("/api/v1/tste/datasets/demo-five/export?format=json").json()
    assert exported["preferences"] == []
    text = client.get("/api/v1/tste/datasets/demo-five/export?format=json").text
    assert "AI設計の経験を積みたい" not in text
    assert "career_goals" not in text.replace('"preferences": []', "")


def test_invalid_export_format_is_rejected(client: TestClient) -> None:
    assert client.get("/api/v1/tste/datasets/demo-five/export?format=xml").status_code == 422


# ---- replanning, policy and manual edits (TSTE-005) -------------------------------------------


def create_run(client: TestClient, **body: object) -> dict[str, Any]:
    response = client.post("/api/v1/tste/datasets/demo-five/scenarios", json=body)
    assert response.status_code == 201
    result: dict[str, Any] = response.json()
    return result


def absent_event(person_id: str) -> dict[str, str]:
    return {"eventType": "member_unavailable", "personId": person_id}


def test_recompute_reports_impact_and_diff_for_a_senior_absence(client: TestClient) -> None:
    base = create_run(client)
    response = client.post(
        f"/api/v1/tste/scenarios/{base['runId']}/recompute",
        json={"events": [absent_event("p-a")]},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["baseRunId"] == base["runId"]
    assert body["after"]["parentRunId"] == base["runId"]
    assert body["after"]["appliedEvents"][0]["eventType"] == "member_unavailable"
    assert body["impact"]["affectedRoleIds"] == ["role-ai-design"]
    assert any("不在" in reason for reason in body["impact"]["reasons"])
    assert body["impact"]["uncoveredNeeds"]
    assert body["diff"]["snapshotChanged"] is True
    assigned = {
        a["personId"]
        for s in body["after"]["run"]["scenarios"]
        for a in s["proposal"]["assignments"]
    }
    assert "p-a" not in assigned
    again = client.get(f"/api/v1/tste/scenarios/{base['runId']}").json()
    assert again == base


def test_events_accumulate_across_recomputes(client: TestClient) -> None:
    base = create_run(client)
    first = client.post(
        f"/api/v1/tste/scenarios/{base['runId']}/recompute", json={"events": [absent_event("p-a")]}
    ).json()
    second = client.post(
        f"/api/v1/tste/scenarios/{first['after']['runId']}/recompute",
        json={"events": [absent_event("p-d")]},
    ).json()
    assert [e["personId"] for e in second["after"]["appliedEvents"]] == ["p-a", "p-d"]
    assigned = {
        a["personId"]
        for s in second["after"]["run"]["scenarios"]
        for a in s["proposal"]["assignments"]
    }
    assert assigned.isdisjoint({"p-a", "p-d"})


def test_recompute_with_only_settings_has_a_diff_but_no_impact(client: TestClient) -> None:
    base = create_run(client)
    body = client.post(
        f"/api/v1/tste/scenarios/{base['runId']}/recompute",
        json={
            "policy": {"maxPeakUtilization": 0.9},
            "pins": [{"roleId": "role-customer", "personId": "p-c"}],
            "exclusions": [{"personId": "p-e"}],
        },
    ).json()
    assert body["impact"] is None
    assert body["after"]["config"]["policy"]["maxPeakUtilization"] == 0.9
    assert body["after"]["config"]["pins"] == [{"roleId": "role-customer", "personId": "p-c"}]
    assert {c["purpose"] for c in body["diff"]["purposes"]} <= {"delivery", "balanced", "growth"}


def test_recompute_keeps_previous_settings_unless_changed(client: TestClient) -> None:
    base = create_run(client, seed=4, pins=[{"roleId": "role-customer", "personId": "p-c"}])
    body = client.post(
        f"/api/v1/tste/scenarios/{base['runId']}/recompute", json={"events": [absent_event("p-e")]}
    ).json()
    assert body["after"]["config"]["seed"] == 4
    assert len(body["after"]["config"]["pins"]) == 1
    cleared = client.post(
        f"/api/v1/tste/scenarios/{base['runId']}/recompute", json={"pins": []}
    ).json()
    assert cleared["after"]["config"]["pins"] == []


def test_run_creation_accepts_policy_pins_and_exclusions(client: TestClient) -> None:
    body = create_run(
        client,
        policy={"verifiedOnly": True},
        exclusions=[{"personId": "p-a", "roleId": "role-customer"}],
    )
    assert body["config"]["policy"]["verifiedOnly"] is True
    assert body["config"]["exclusions"] == [{"personId": "p-a", "roleId": "role-customer"}]


def test_recompute_rejects_bad_requests(client: TestClient) -> None:
    base = create_run(client)
    url = f"/api/v1/tste/scenarios/{base['runId']}/recompute"
    unknown = client.post(url, json={"events": [absent_event("ghost")]})
    assert unknown.status_code == 422
    assert unknown.json()["error"]["code"] == "TSTE_INVALID_REQUEST"
    assert (
        client.post(
            url, json={"events": [{"eventType": "stretch_wish", "personId": "p-c"}]}
        ).status_code
        == 422
    )
    bad_pin = client.post(url, json={"pins": [{"roleId": "role-ghost", "personId": "p-a"}]})
    assert bad_pin.status_code == 422
    assert bad_pin.json()["error"]["code"] == "TSTE_INVALID_REQUEST"
    assert client.post(url, json={"policy": {"loadWeight": -1}}).status_code == 422
    assert client.post("/api/v1/tste/scenarios/run-missing/recompute", json={}).status_code == 404


def test_evaluate_team_blocks_a_violating_edit_and_never_saves_anything(client: TestClient) -> None:
    """AT-10 over HTTP: the edit is judged immediately and can't be marked executable."""
    base = create_run(client)
    edit = {
        "assignments": [
            {"roleId": "role-customer", "personId": "p-a"},
            {"roleId": "role-ai-design", "personId": "p-a"},
            {"roleId": "role-requirements", "personId": "p-b"},
            {"roleId": "role-qa", "personId": "p-c"},
        ]
    }
    response = client.post(f"/api/v1/tste/scenarios/{base['runId']}/evaluate-team", json=edit)
    assert response.status_code == 200
    body = response.json()
    assert body["canMarkExecutable"] is False
    assert any(f["constraintId"] == "capacity:role-ai-design" for f in body["blocking"])
    assert body["evaluation"]["feasibility"] == "infeasible"


def test_evaluate_team_after_events_uses_the_changed_data(client: TestClient) -> None:
    base = create_run(client)
    changed = client.post(
        f"/api/v1/tste/scenarios/{base['runId']}/recompute", json={"events": [absent_event("p-a")]}
    ).json()
    edit = {"assignments": [{"roleId": "role-ai-design", "personId": "p-a"}]}
    body = client.post(
        f"/api/v1/tste/scenarios/{changed['after']['runId']}/evaluate-team", json=edit
    ).json()
    assert any(
        f["constraintId"] == "capacity:role-ai-design" and "0h" in f["message"]
        for f in body["blocking"]
    )


def test_evaluate_team_rejects_unknown_people_and_runs(client: TestClient) -> None:
    base = create_run(client)
    bad = client.post(
        f"/api/v1/tste/scenarios/{base['runId']}/evaluate-team",
        json={"assignments": [{"roleId": "role-qa", "personId": "ghost"}]},
    )
    assert bad.status_code == 422
    assert (
        client.post(
            "/api/v1/tste/scenarios/run-missing/evaluate-team", json={"assignments": []}
        ).status_code
        == 404
    )


def test_replan_responses_carry_no_person_scores_rankings_or_relationship_fields(
    client: TestClient,
) -> None:
    base = create_run(client)
    recompute = client.post(
        f"/api/v1/tste/scenarios/{base['runId']}/recompute",
        json={"events": [absent_event("p-a"), {"eventType": "coordination_issue"}]},
    ).json()
    edit = client.post(
        f"/api/v1/tste/scenarios/{base['runId']}/evaluate-team",
        json={"assignments": [{"roleId": "role-qa", "personId": "p-d"}]},
    ).json()
    for payload in (recompute, edit):
        assert {k for k in keys(payload) if tokens(k) & FORBIDDEN_TOKENS} == set()
