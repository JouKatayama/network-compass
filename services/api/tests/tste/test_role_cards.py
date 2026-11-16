"""Role Card edits (FR-002): what PL / Staffing may change, and what a run remembers."""

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.infrastructure.database import Base
from app.infrastructure.persistence.tste_person import SqlAlchemyTstePersonStore
from app.tste.application.catalog import DEFAULT_CATALOG
from app.tste.domain.role_cards import RoleCardInput, apply_role_cards, build_role_card
from app.tste.fixtures.demo import AI_DESIGN, KNOWLEDGE, build_five_person_demo
from tests.tste.test_decisions import BASE, audit, client, role

__all__ = ["client"]

DEMO = build_five_person_demo()
AI_ROLE = "role-ai-design"
URL = f"{BASE}/datasets/demo-five/roles/{AI_ROLE}"


def card(**fields: Any) -> dict[str, Any]:
    base = {
        "title": "AI設計（改）",
        "objective": "AI 支援の設計と品質レビュー",
        "capacityHoursPerWeek": 12,
        "requiredReviewTouchpointsPerWeek": 1,
        "isCritical": True,
        "allowsStretch": True,
        "requiredSkills": [
            {"skillId": AI_DESIGN, "minEvidenceLevel": "L3", "mustVerify": True, "severity": "hard"}
        ],
    }
    return {**base, **fields}


def put(client: TestClient, body: dict[str, Any], who: str = "pl", url: str = URL) -> Any:
    return client.put(url, json=body, headers=role(who))


def overview(client: TestClient, who: str = "pl") -> dict[str, Any]:
    response = client.get(f"{BASE}/datasets/demo-five/overview", headers=role(who))
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    return body


def the_role(body: dict[str, Any]) -> dict[str, Any]:
    return next(r for r in body["roles"] if r["roleId"] == AI_ROLE)


def new_run(client: TestClient) -> dict[str, Any]:
    response = client.post(f"{BASE}/datasets/demo-five/scenarios", json={}, headers=role("pl"))
    assert response.status_code == 201
    body: dict[str, Any] = response.json()
    return body


# ---- domain ----


def test_an_edit_changes_only_the_editable_fields() -> None:
    existing = next(r for r in DEMO.roles if r.role_id == AI_ROLE)
    data = RoleCardInput.model_validate(
        {
            "title": "AI設計（改）",
            "objective": "目的",
            "capacity_hours_per_week": 8,
            "required_review_touchpoints_per_week": 0,
            "is_critical": False,
            "allows_stretch": True,
            "required_skills": [
                {"skill_id": AI_DESIGN, "min_evidence_level": "L2"},
            ],
        }
    )
    edited = build_role_card(existing, data)
    assert edited.title == "AI設計（改）" and edited.capacity_hours_per_week == 8
    assert (edited.role_id, edited.project_id, edited.period, edited.hard_rules) == (
        existing.role_id,
        existing.project_id,
        existing.period,
        existing.hard_rules,
    )


def test_an_edited_card_replaces_only_its_own_role() -> None:
    existing = next(r for r in DEMO.roles if r.role_id == AI_ROLE)
    edited = existing.model_copy(update={"title": "別名"})
    after = apply_role_cards(DEMO, (edited,))
    assert [r.title for r in after.roles if r.role_id == AI_ROLE] == ["別名"]
    assert [r for r in after.roles if r.role_id != AI_ROLE] == [
        r for r in DEMO.roles if r.role_id != AI_ROLE
    ]
    assert apply_role_cards(DEMO, ()) is DEMO


@pytest.mark.parametrize(
    "fields",
    [
        {"title": ""},
        {"capacity_hours_per_week": 0},
        {"capacity_hours_per_week": 61},
        {"required_review_touchpoints_per_week": 21},
        {"required_skills": []},
    ],
)
def test_invalid_cards_are_refused(fields: dict[str, Any]) -> None:
    base = {
        "title": "t",
        "objective": "o",
        "capacity_hours_per_week": 8,
        "required_review_touchpoints_per_week": 0,
        "is_critical": True,
        "allows_stretch": False,
        "required_skills": [{"skill_id": AI_DESIGN, "min_evidence_level": "L2"}],
    }
    with pytest.raises(ValueError):
        RoleCardInput.model_validate({**base, **fields})


def test_a_requirement_of_unknown_level_is_refused() -> None:
    with pytest.raises(ValueError):
        RoleCardInput.model_validate(
            {
                "title": "t",
                "objective": "o",
                "capacity_hours_per_week": 8,
                "required_review_touchpoints_per_week": 0,
                "is_critical": True,
                "allows_stretch": False,
                "required_skills": [{"skill_id": AI_DESIGN, "min_evidence_level": "unknown"}],
            }
        )


# ---- the API ----


def test_an_edit_shows_up_in_the_overview(client: TestClient) -> None:
    assert put(client, card()).status_code == 200
    edited = the_role(overview(client))
    assert edited["title"] == "AI設計（改）" and edited["capacityHoursPerWeek"] == 12
    assert edited["allowsStretch"] is True
    assert len(overview(client)["roles"]) == len(DEFAULT_CATALOG["demo-five"].build().roles)


def test_only_pl_and_staffing_may_edit(client: TestClient) -> None:
    for who in ("pl", "staffing"):
        assert put(client, card(), who).status_code == 200
    for who in ("member", "tno_hr", "admin"):
        assert put(client, card(), who).status_code == 403
    assert the_role(overview(client))["title"] == "AI設計（改）"


def test_a_refused_edit_changes_nothing(client: TestClient) -> None:
    put(client, card(title="変更前"))
    put(client, card(title="変更後"), who="member")
    assert the_role(overview(client))["title"] == "変更前"


def test_unknown_roles_and_datasets_are_not_found(client: TestClient) -> None:
    assert put(client, card(), url=f"{BASE}/datasets/demo-five/roles/role-ghost").status_code == 404
    assert put(client, card(), url=f"{BASE}/datasets/nope/roles/{AI_ROLE}").status_code == 404


def test_an_unknown_skill_is_refused(client: TestClient) -> None:
    body = card(requiredSkills=[{"skillId": "TEC-NOPE", "minEvidenceLevel": "L2"}])
    assert put(client, body).status_code == 422
    assert the_role(overview(client))["title"] == "AI設計"


@pytest.mark.parametrize(
    "fields",
    [
        {"capacityHoursPerWeek": 0},
        {"requiredSkills": []},
        {"title": ""},
        {"requiredSkills": [{"skillId": AI_DESIGN, "minEvidenceLevel": "unknown"}]},
        {"roleId": "role-other"},
        {"hardRules": []},
        {"period": {"start": "2026-01-01", "end": "2026-02-01"}},
    ],
)
def test_invalid_or_uneditable_fields_are_refused(
    client: TestClient, fields: dict[str, Any]
) -> None:
    assert put(client, card(**fields)).status_code == 422


def test_the_same_skill_twice_is_refused(client: TestClient) -> None:
    skill = {"skillId": AI_DESIGN, "minEvidenceLevel": "L2"}
    assert put(client, card(requiredSkills=[skill, skill])).status_code == 422


def test_identity_period_and_hard_rules_are_kept(client: TestClient) -> None:
    before = the_role(overview(client))
    put(client, card())
    after = the_role(overview(client))
    for key in ("roleId", "projectId", "period", "hardRules"):
        assert after[key] == before[key]


# ---- what the engine and the runs do with it ----


def test_the_next_run_uses_the_edited_card(client: TestClient) -> None:
    put(client, card(title="AI設計（改）", requiredReviewTouchpointsPerWeek=3))
    run = new_run(client)
    assert next(r for r in run["roles"] if r["roleId"] == AI_ROLE)["title"] == "AI設計（改）"
    assert [r["roleId"] for r in run["personInputs"]["roles"]] == [AI_ROLE]


def test_a_run_keeps_the_cards_it_was_made_with(client: TestClient) -> None:
    before = new_run(client)
    assert before["personInputs"]["roles"] == []
    put(client, card(title="AI設計（改）"))
    reloaded = client.get(f"{BASE}/scenarios/{before['runId']}", headers=role("pl")).json()
    assert next(r for r in reloaded["roles"] if r["roleId"] == AI_ROLE)["title"] == "AI設計"
    assert reloaded["personInputs"]["roles"] == []


def test_recomputing_after_an_edit_shows_the_effect_in_the_diff(client: TestClient) -> None:
    before = new_run(client)
    put(client, card(capacityHoursPerWeek=40))
    result = client.post(
        f"{BASE}/scenarios/{before['runId']}/recompute", json={}, headers=role("pl")
    ).json()
    assert result["diff"]["snapshotChanged"] is True
    assert [r["roleId"] for r in result["after"]["personInputs"]["roles"]] == [AI_ROLE]


def test_a_tighter_requirement_changes_what_can_be_proposed(client: TestClient) -> None:
    """Raising a role's workload beyond anyone's availability must not still look feasible."""
    put(client, card(capacityHoursPerWeek=60))
    run = new_run(client)
    scenarios = run["run"]["scenarios"]
    if scenarios:
        assert all(s["evaluation"]["feasibility"] != "feasible" for s in scenarios)
    else:
        assert run["run"]["failure"] is not None


def test_two_edits_to_the_same_role_leave_one_card(client: TestClient) -> None:
    put(client, card(title="一回目"))
    put(client, card(title="二回目"))
    run = new_run(client)
    assert [r["title"] for r in run["personInputs"]["roles"]] == ["二回目"]


def test_other_datasets_are_not_affected(client: TestClient) -> None:
    put(client, card())
    other = client.get(f"{BASE}/datasets/demo-extended/overview", headers=role("pl")).json()
    assert all(r["title"] != "AI設計（改）" for r in other["roles"])


def test_the_export_reflects_the_edit_and_keeps_preferences_out(client: TestClient) -> None:
    put(client, card(title="AI設計（改）"))
    text = client.get(f"{BASE}/datasets/demo-five/export?format=json", headers=role("pl")).text
    assert "AI設計（改）" in text and json.loads(text)["preferences"] == []


# ---- audit ----


def test_edits_and_refusals_are_audited_without_the_content(client: TestClient) -> None:
    put(client, card(title="秘密のタイトル123"))
    put(client, card(), who="member")
    events = audit(client)
    mine = [e for e in events if e["action"] == "edit_role_card"]
    assert {e["outcome"] for e in mine} == {"allowed", "denied"}
    assert any(e["detail"] == "edit_role" and e["targetId"] == AI_ROLE for e in mine)
    assert "秘密のタイトル123" not in json.dumps(events, ensure_ascii=False)


def test_the_knowledge_skill_can_be_added_as_a_soft_requirement(client: TestClient) -> None:
    skills = [
        {"skillId": AI_DESIGN, "minEvidenceLevel": "L3"},
        {"skillId": KNOWLEDGE, "minEvidenceLevel": "L1", "severity": "soft", "mustVerify": False},
    ]
    assert put(client, card(requiredSkills=skills)).status_code == 200
    edited = the_role(overview(client))
    assert {s["skillId"]: s["severity"] for s in edited["requiredSkills"]} == {
        AI_DESIGN: "hard",
        KNOWLEDGE: "soft",
    }


def test_the_same_role_id_in_two_datasets_keeps_two_separate_cards() -> None:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    existing = next(r for r in DEMO.roles if r.role_id == AI_ROLE)
    with sessionmaker(engine, expire_on_commit=False)() as session:
        store = SqlAlchemyTstePersonStore(session)
        store.save_role_card("dataset-a", existing.model_copy(update={"title": "A案"}))
        store.save_role_card("dataset-b", existing.model_copy(update={"title": "B案"}))
        store.save_role_card("dataset-a", existing.model_copy(update={"title": "A案（再編集）"}))
        assert [r.title for r in store.load_inputs("dataset-a").roles] == ["A案（再編集）"]
        assert [r.title for r in store.load_inputs("dataset-b").roles] == ["B案"]
        assert store.load_inputs("dataset-c").roles == ()
