"""ADR-017 Slice 1: the TCI routes. Flag, identity, existence secrecy, audit and the wire shape."""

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
from app.tci.domain.context import all_recommendations, build_brief, explain, find_context
from app.tci.domain.fixtures import SYNTHETIC_TCI_V1 as DATA

BASE = "/api/v1/tci"
A, B = "project-demo-a", "project-demo-b"


def who(actor: str = "member-demo-01", role: str = "member") -> dict[str, str]:
    return {"X-TCI-Role": role, "X-TCI-Actor": actor}


def make_client(
    *, tci: bool = True, environment: ApiEnvironment = ApiEnvironment.TEST
) -> Iterator[TestClient]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    app = create_app(
        settings=ApiSettings(environment=environment, tci=tci),
        session_factory=sessionmaker(engine, expire_on_commit=False),
    )
    with TestClient(app) as client:
        yield client
    engine.dispose()


@pytest.fixture
def on() -> Iterator[TestClient]:
    yield from make_client()


@pytest.fixture
def off() -> Iterator[TestClient]:
    yield from make_client(tci=False)


def body(response: Any) -> dict[str, Any]:
    return {k: v for k, v in response.json()["error"].items() if k != "requestId"}


# ---- the flag (AT-TCI-21, 22, 27) ----


def test_with_the_flag_off_no_tci_route_exists(off: TestClient) -> None:
    for path in (
        "/me/projects",
        f"/projects/{A}/brief",
        f"/projects/{A}/recommendations",
        "/audit",
    ):
        assert off.get(BASE + path, headers=who()).status_code == 404
    assert not [p for p in off.get("/openapi.json").json()["paths"] if "/tci" in p]


def test_with_the_flag_on_the_routes_are_documented(on: TestClient) -> None:
    paths = set(on.get("/openapi.json").json()["paths"])
    assert {
        f"{BASE}/me/projects",
        f"{BASE}/projects/{{project_id}}/brief",
        f"{BASE}/projects/{{project_id}}/recommendations",
        f"{BASE}/recommendations/{{recommendation_id}}/explanation",
        f"{BASE}/audit",
    } <= paths


def test_the_flag_changes_nothing_else(on: TestClient, off: TestClient) -> None:
    others_on = {p for p in on.get("/openapi.json").json()["paths"] if "/tci" not in p}
    others_off = set(off.get("/openapi.json").json()["paths"])
    assert others_on == others_off


# ---- identity ----


def test_no_identity_no_answer(on: TestClient) -> None:
    assert on.get(f"{BASE}/projects/{A}/brief").status_code == 401
    assert on.get(f"{BASE}/projects/{A}/brief", headers={"X-TCI-Role": "member"}).status_code == 401


def test_a_role_that_does_not_exist_is_refused(on: TestClient) -> None:
    assert on.get(f"{BASE}/me/projects", headers=who(role="pl")).status_code == 400


def test_production_without_a_configured_identity_refuses_everything() -> None:
    for client in make_client(environment=ApiEnvironment.PRODUCTION):
        response = client.get(f"{BASE}/projects/{A}/brief", headers=who())
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "TCI_AUTH_NOT_CONFIGURED"


def test_the_demo_identity_cannot_be_enabled_in_production() -> None:
    with pytest.raises(ValueError):
        ApiSettings(environment=ApiEnvironment.PRODUCTION, tci_auth="demo")


# ---- what a member gets (AT-TCI-01, 09, 15) ----


def test_a_member_lists_only_their_projects(on: TestClient) -> None:
    mine = on.get(f"{BASE}/me/projects", headers=who()).json()
    assert [p["projectId"] for p in mine["projects"]] == [A]
    assert mine["dataClass"] == "synthetic" and mine["mode"] == "shadow"
    other = on.get(f"{BASE}/me/projects", headers=who("member-demo-04")).json()
    assert [p["projectId"] for p in other["projects"]] == [B]


def test_the_brief_on_the_wire_is_the_one_built_directly(on: TestClient) -> None:
    response = on.get(f"{BASE}/projects/{A}/brief", headers=who())
    assert response.status_code == 200
    context = find_context(DATA, "member-demo-01", A)
    assert context is not None
    assert response.json() == build_brief(DATA, context).model_dump(mode="json", by_alias=True)


def test_the_recommendations_and_their_explanations_match_the_domain(on: TestClient) -> None:
    for actor in ("member-demo-01", "member-demo-02", "member-demo-03"):
        listed = on.get(f"{BASE}/projects/{A}/recommendations", headers=who(actor))
        assert listed.status_code == 200
        context = find_context(DATA, actor, A)
        assert context is not None
        direct = all_recommendations(DATA, context)
        assert [i["recommendationId"] for i in listed.json()["items"]] == [
            r.recommendation_id for r in direct
        ]
        for rec in direct:
            explained = on.get(
                f"{BASE}/recommendations/{rec.recommendation_id}/explanation", headers=who(actor)
            )
            assert explained.status_code == 200
            assert explained.json() == explain(DATA, rec).model_dump(mode="json", by_alias=True)


def test_the_same_request_returns_the_same_body(on: TestClient) -> None:
    first = on.get(f"{BASE}/projects/{A}/recommendations", headers=who("member-demo-03"))
    second = on.get(f"{BASE}/projects/{A}/recommendations", headers=who("member-demo-03"))
    assert first.content == second.content


# ---- existence secrecy (AT-TCI-02, 03, 15) ----


def test_a_project_you_are_not_in_looks_exactly_like_one_that_does_not_exist(
    on: TestClient,
) -> None:
    for tail in ("brief", "recommendations"):
        real = on.get(f"{BASE}/projects/{B}/{tail}", headers=who("member-demo-01"))
        missing = on.get(f"{BASE}/projects/project-nope/{tail}", headers=who("member-demo-01"))
        stranger = on.get(f"{BASE}/projects/{A}/{tail}", headers=who("member-nobody"))
        assert real.status_code == missing.status_code == stranger.status_code == 404
        assert body(real) == body(missing) == body(stranger)
        assert B not in real.text and "project-nope" not in missing.text


def test_someone_elses_recommendation_id_is_not_found_for_you(on: TestClient) -> None:
    mine = on.get(f"{BASE}/projects/{A}/recommendations", headers=who("member-demo-02")).json()
    rec_id = mine["items"][0]["recommendationId"]
    assert (
        on.get(
            f"{BASE}/recommendations/{rec_id}/explanation", headers=who("member-demo-01")
        ).status_code
        == 404
    )
    assert (
        on.get(f"{BASE}/recommendations/tci-rec-nothing/explanation", headers=who()).status_code
        == 404
    )
    unknown = on.get(f"{BASE}/recommendations/tci-rec-nothing/explanation", headers=who())
    theirs = on.get(f"{BASE}/recommendations/{rec_id}/explanation", headers=who("member-demo-01"))
    assert body(unknown) == body(theirs)


def test_no_response_names_an_asset_or_project_the_member_may_not_see(on: TestClient) -> None:
    blob = ""
    for path in (f"/projects/{A}/brief", f"/projects/{A}/recommendations", "/me/projects"):
        for actor in ("member-demo-01", "member-demo-02", "member-demo-03"):
            blob += on.get(BASE + path, headers=who(actor)).text
    for word in (
        "顧客X向け提案書",
        "設計ドラフト Agent",
        "旧設計ガイド",
        "別案件",
        "project-demo-b",
        "asset-b-memo",
    ):
        assert word not in blob


# ---- who may do what (AT-TCI-14 for the part that exists) ----


@pytest.mark.parametrize(
    "path",
    ["/me/projects", f"/projects/{A}/brief", f"/projects/{A}/recommendations"],
)
def test_an_administrator_sees_the_trail_and_no_content(on: TestClient, path: str) -> None:
    assert on.get(BASE + path, headers=who("admin-demo", "admin")).status_code == 403


def test_a_member_cannot_read_the_audit(on: TestClient) -> None:
    assert on.get(f"{BASE}/audit", headers=who()).status_code == 403
    assert on.get(f"{BASE}/audit", headers=who("admin-demo", "admin")).status_code == 200


def test_every_read_is_audited_with_codes_only(on: TestClient) -> None:
    on.get(f"{BASE}/projects/{A}/brief", headers=who())
    on.get(f"{BASE}/projects/{B}/brief", headers=who())
    on.get(f"{BASE}/projects/{A}/brief", headers=who("admin-demo", "admin"))
    events = on.get(f"{BASE}/audit", headers=who("admin-demo", "admin")).json()["events"]
    seen = {(e["actorRole"], e["action"], e["outcome"], e["targetId"]) for e in events}
    assert ("member", "view_brief", "allowed", A) in seen
    assert ("member", "view_brief", "denied", B) in seen
    assert ("admin", "view_brief", "denied", A) in seen
    text = str(events)
    assert "設計" not in text and "顧客" not in text and "テンプレート" not in text


def test_the_audit_limit_is_checked(on: TestClient) -> None:
    assert on.get(f"{BASE}/audit?limit=0", headers=who("admin-demo", "admin")).status_code == 422
    assert on.get(f"{BASE}/audit?limit=201", headers=who("admin-demo", "admin")).status_code == 422
