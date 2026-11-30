"""GET /me/insights: for the signed-in person only, from their own records. Stores nothing."""

import json
from typing import Any

import pytest
from sqlalchemy import Engine, event

from app.domain.insights import MAX_INSIGHTS, NOTICE
from tests.api.test_api_v01 import ApiFixture, api_fixture  # noqa: F401  (a pytest fixture)

PERSONAS = [f"P{n:03d}" for n in (1, 2, 3, 5, 8, 10, 18, 40, 67, 100, 201, 250)]
FORBIDDEN = (
    "孤立",
    "離職",
    "リスク",
    "スコア",
    "順位",
    "ランキング",
    "相性",
    "不足",
    "足りない",
    "遅れ",
)


def persona(code: str) -> dict[str, str]:
    return {"X-Network-Compass-Persona": code}


def get(fixture: ApiFixture, path: str, code: str = "P001") -> Any:
    return fixture.client.get(f"/api/v1/me/{path}", headers=persona(code))


def test_the_response_is_a_short_list_and_says_who_sees_it(api_fixture: ApiFixture) -> None:  # noqa: F811
    response = get(api_fixture, "insights")
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"items", "notice"}
    assert body["notice"] == NOTICE
    assert len(body["items"]) <= MAX_INSIGHTS
    for item in body["items"]:
        assert set(item) == {"insightId", "kind", "headline", "basis", "action"}
        assert set(item["action"]) <= {"kind", "label", "organizationId"}


@pytest.mark.parametrize("code", PERSONAS)
def test_each_organisation_insight_matches_a_gap_the_person_already_sees(
    api_fixture: ApiFixture,  # noqa: F811
    code: str,
) -> None:
    items = get(api_fixture, "insights", code).json()["items"]
    gaps = get(api_fixture, "network-gaps", code).json()["gaps"]
    org_gap_labels = [g["label"] for g in gaps if g["gapType"] == "ORG_DIVERSITY"]
    bridges = [i for i in items if i["kind"] == "ORG_BRIDGE"]
    assert len(bridges) == len(org_gap_labels)
    for bridge, label in zip(bridges, org_gap_labels, strict=True):
        name = label.removesuffix("とのつながりがない")
        assert name in bridge["headline"]
        assert bridge["action"]["kind"] == "PEOPLE_SEARCH"
        assert bridge["action"]["organizationId"]


@pytest.mark.parametrize("code", PERSONAS)
def test_the_skill_invitation_appears_exactly_when_all_declared_skills_are_private(
    api_fixture: ApiFixture,  # noqa: F811
    code: str,
) -> None:
    skills = get(api_fixture, "skills", code).json()["skills"]
    should = bool(skills) and not any(s["isPublic"] for s in skills)
    kinds = [i["kind"] for i in get(api_fixture, "insights", code).json()["items"]]
    assert ("SKILL_VISIBILITY" in kinds) is should


def test_every_persona_gets_kind_wording_and_nobody_elses_name(
    api_fixture: ApiFixture,  # noqa: F811
) -> None:
    names = {p.display_name for p in api_fixture.dataset.people}
    for code in PERSONAS:
        text = json.dumps(get(api_fixture, "insights", code).json(), ensure_ascii=False)
        assert [w for w in FORBIDDEN if w in text] == [], code
        assert [n for n in names if n in text] == [], code


def test_the_same_person_gets_the_same_answer_twice(api_fixture: ApiFixture) -> None:  # noqa: F811
    first = get(api_fixture, "insights", "P010")
    second = get(api_fixture, "insights", "P010")
    assert first.content == second.content


def test_asking_changes_nothing_in_the_database(api_fixture: ApiFixture) -> None:  # noqa: F811
    engine = api_fixture.session_factory.kw["bind"]
    assert isinstance(engine, Engine)
    writes: list[str] = []

    def watch(_conn: Any, _cur: Any, statement: str, *_rest: Any) -> None:
        if statement.lstrip().split(" ", 1)[0].upper() in {"INSERT", "UPDATE", "DELETE"}:
            writes.append(statement)

    event.listen(engine, "before_cursor_execute", watch)
    try:
        for code in PERSONAS:
            assert get(api_fixture, "insights", code).status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", watch)
    assert writes == []


def test_an_unknown_persona_is_refused_like_everywhere_else(api_fixture: ApiFixture) -> None:  # noqa: F811
    response = get(api_fixture, "insights", "P999999")
    assert response.status_code in {401, 404, 422}
    assert "items" not in response.json()


def test_the_existing_gap_answer_is_unchanged(api_fixture: ApiFixture) -> None:  # noqa: F811
    for code in PERSONAS[:4]:
        for gap in get(api_fixture, "network-gaps", code).json()["gaps"]:
            assert set(gap) == {"gapType", "label", "severity"}


def test_the_route_is_documented_as_the_persons_own(api_fixture: ApiFixture) -> None:  # noqa: F811
    paths = api_fixture.client.get("/openapi.json").json()["paths"]
    assert "get" in paths["/api/v1/me/insights"]
    assert not [p for p in paths if "insights" in p and not p.startswith("/api/v1/me/")]
