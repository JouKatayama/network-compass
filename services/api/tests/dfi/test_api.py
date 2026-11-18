from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.infrastructure.database import Base
from app.main import create_app
from app.settings import ApiEnvironment, ApiSettings

BASE = "/api/v1/dfi"


def make_client(
    environment: ApiEnvironment = ApiEnvironment.TEST,
    *,
    dfi: bool = True,
    analytics: bool = False,
    min_cell: int | None = None,
) -> Iterator[TestClient]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    app = create_app(
        settings=ApiSettings(
            environment=environment, dfi=dfi, dfi_analytics=analytics, dfi_min_cell=min_cell
        ),
        session_factory=sessionmaker(engine, expire_on_commit=False),
    )
    with TestClient(app) as test_client:
        yield test_client
    engine.dispose()


@pytest.fixture
def client() -> Iterator[TestClient]:
    yield from make_client()


def who(role: str, actor: str) -> dict[str, str]:
    return {"X-DFI-Role": role, "X-DFI-Actor": actor}


MEMBER = who("member", "m-requester")
PL = who("pl", "m-pl")


def due(days: int = 2) -> str:
    return (datetime.now(UTC) + timedelta(days=days)).isoformat()


def body(decision_type: str = "verification_scope_change", **changes: Any) -> dict[str, Any]:
    return {
        "projectRef": "project-demo-a",
        "taskRef": "task-02",
        "question": "合成データの検証対象を追加するか",
        "decisionType": decision_type,
        "dueAt": due(),
        **changes,
    }


def pending(client: TestClient, decision_type: str = "verification_scope_change") -> str:
    created = client.post(f"{BASE}/requests", json=body(decision_type), headers=MEMBER)
    assert created.status_code == 201
    request_id: str = created.json()["request"]["requestId"]
    assert client.post(f"{BASE}/requests/{request_id}/submit", headers=MEMBER).status_code == 200
    return request_id


# ---- the flag and the doors ----


def test_with_the_flag_off_the_routes_do_not_exist() -> None:
    off = next(make_client(dfi=False))
    assert off.get(f"{BASE}/requests", headers=MEMBER).status_code == 404
    assert off.post(f"{BASE}/requests", json=body(), headers=MEMBER).status_code == 404
    assert not [p for p in off.get("/openapi.json").json()["paths"] if "/dfi" in p]


def test_with_the_flag_on_the_routes_are_in_the_contract(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    assert f"{BASE}/requests" in paths
    assert f"{BASE}/requests/{{request_id}}/record-agreement" in paths


@pytest.mark.parametrize(
    "headers", [{}, who("pl", "m-pl"), who("admin", "a"), who("ceo", "x"), {"X-DFI-Role": ""}]
)
def test_production_stays_closed_whatever_a_caller_claims(headers: dict[str, str]) -> None:
    prod = next(make_client(ApiEnvironment.PRODUCTION))
    for url in (f"{BASE}/requests", f"{BASE}/audit"):
        response = prod.get(url, headers=headers)
        assert response.status_code == 401, url
        assert response.json()["error"]["code"] == "DFI_AUTH_NOT_CONFIGURED"


def test_no_role_is_assumed_when_none_is_given(client: TestClient) -> None:
    for headers in ({}, {"X-DFI-Role": "pl"}, {"X-DFI-Actor": "m-pl"}):
        response = client.get(f"{BASE}/requests", headers=headers)
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "DFI_IDENTITY_REQUIRED"


def test_an_unknown_role_or_a_malformed_actor_is_refused(client: TestClient) -> None:
    assert client.get(f"{BASE}/requests", headers=who("ceo", "x")).status_code == 400
    assert client.get(f"{BASE}/requests", headers=who("pl", "bad actor!")).status_code == 400


# ---- the flow over HTTP ----


def test_a_judgment_goes_from_request_to_a_recorded_agreement(client: TestClient) -> None:
    created = client.post(f"{BASE}/requests", json=body(), headers=MEMBER).json()
    assert created["request"]["status"] == "draft"
    assert created["request"]["dataClass"] == "synthetic"
    assert created["request"]["mode"] == "shadow"
    assert "正式な承認ではありません" in created["disclaimer"]
    request_id = created["request"]["requestId"]

    submitted = client.post(f"{BASE}/requests/{request_id}/submit", headers=MEMBER).json()
    assert submitted["request"]["status"] == "pending_review"
    classification = submitted["request"]["classification"]
    assert (classification["proposedLevel"], classification["ownerRole"]) == ("l3", "pl")
    assert classification["unresolvedConditions"] == ["利用条件を確認すること"]

    inbox = client.get(f"{BASE}/requests", headers=PL).json()["requests"]
    assert [v["request"]["requestId"] for v in inbox] == [request_id]
    assert inbox[0]["canReview"] is True

    agreed = client.post(
        f"{BASE}/requests/{request_id}/record-agreement",
        json={"expectedRevision": 1},
        headers=PL,
    )
    assert agreed.status_code == 200
    assert agreed.json()["request"]["status"] == "agreed_on_record"

    history = client.get(f"{BASE}/requests/{request_id}/history", headers=MEMBER).json()["events"]
    assert [e["newStatus"] for e in history] == ["pending_review", "agreed_on_record"]
    assert client.get(f"{BASE}/requests", headers=PL).json()["requests"] == []


def test_information_is_asked_for_answered_and_the_old_look_is_refused(
    client: TestClient,
) -> None:
    request_id = pending(client)
    asked = client.post(
        f"{BASE}/requests/{request_id}/request-info",
        json={"reason": "利用条件を教えて"},
        headers=PL,
    )
    assert asked.status_code == 200
    seen = client.get(f"{BASE}/requests/{request_id}", headers=MEMBER).json()
    assert (seen["request"]["status"], seen["request"]["reviewNote"]) == (
        "needs_information",
        "利用条件を教えて",
    )
    answered = client.post(
        f"{BASE}/requests/{request_id}/resubmit",
        json={
            "question": "A 案件のみ追加するか",
            "decisionType": "verification_scope_change",
            "dueAt": due(),
        },
        headers=MEMBER,
    )
    assert answered.json()["request"]["revision"] == 2
    stale = client.post(
        f"{BASE}/requests/{request_id}/record-agreement", json={"expectedRevision": 1}, headers=PL
    )
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "DFI_REQUEST_REVISED"


def test_a_decline_needs_a_reason(client: TestClient) -> None:
    request_id = pending(client)
    url = f"{BASE}/requests/{request_id}/record-decline"
    assert client.post(url, json={"expectedRevision": 1}, headers=PL).status_code == 422
    assert client.post(
        url, json={"expectedRevision": 1, "reason": "  "}, headers=PL
    ).status_code in (
        409,
        422,
    )
    done = client.post(url, json={"expectedRevision": 1, "reason": "範囲が広すぎる"}, headers=PL)
    assert done.json()["request"]["status"] == "declined_on_record"


def test_the_formal_route_and_unknown_policies_cannot_be_recorded(client: TestClient) -> None:
    gated = client.post(
        f"{BASE}/requests",
        json=body("internal_doc_structure", riskFlags=["contract"]),
        headers=MEMBER,
    ).json()["request"]["requestId"]
    client.post(f"{BASE}/requests/{gated}/submit", headers=MEMBER)
    unknown = pending(client, "something_new")
    for request_id in (gated, unknown):
        assert client.get(f"{BASE}/requests/{request_id}", headers=PL).status_code == 404
    for request_id, who_ in ((gated, MEMBER), (unknown, MEMBER)):
        view = client.get(f"{BASE}/requests/{request_id}", headers=who_).json()
        assert view["canReview"] is False
        assert view["request"]["status"] == "pending_review"


def test_a_passed_deadline_is_shown_and_never_becomes_an_agreement(client: TestClient) -> None:
    created = client.post(f"{BASE}/requests", json=body(dueAt=due(days=-1)), headers=MEMBER).json()[
        "request"
    ]["requestId"]
    client.post(f"{BASE}/requests/{created}/submit", headers=MEMBER)
    view = client.get(f"{BASE}/requests/{created}", headers=MEMBER).json()
    assert (view["overdue"], view["request"]["status"]) == (True, "pending_review")
    asked = client.post(
        f"{BASE}/requests/{created}/escalate", json={"reason": "due_date_passed"}, headers=MEMBER
    )
    assert asked.json()["request"]["status"] == "escalation_requested"
    sponsor = client.get(f"{BASE}/requests/{created}", headers=who("sponsor", "m-sponsor"))
    assert sponsor.status_code == 200
    assert sponsor.json()["canReview"] is True


# ---- refusals ----


def test_refusals_say_only_what_the_code_says(client: TestClient) -> None:
    request_id = pending(client)
    stranger = who("member", "m-other")
    assert client.get(f"{BASE}/requests/{request_id}", headers=stranger).status_code == 404
    assert client.get(f"{BASE}/requests/jdg-nope", headers=stranger).status_code == 404
    same = client.get(f"{BASE}/requests/{request_id}", headers=stranger).json()
    nope = client.get(f"{BASE}/requests/jdg-nope", headers=stranger).json()
    assert same["error"]["code"] == nope["error"]["code"] == "DFI_REQUEST_NOT_FOUND"
    assert same["error"]["message"] == nope["error"]["message"]

    member_review = client.post(
        f"{BASE}/requests/{request_id}/record-agreement",
        json={"expectedRevision": 1},
        headers=who("member", "m-colleague"),
    )
    assert member_review.status_code == 403
    assert member_review.json()["error"]["code"] == "DFI_FORBIDDEN"

    again = client.post(f"{BASE}/requests/{request_id}/submit", headers=MEMBER)
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "DFI_INVALID_TRANSITION"


def test_the_response_carries_no_score_rank_or_relationship_vocabulary(client: TestClient) -> None:
    request_id = pending(client)
    text = client.get(f"{BASE}/requests/{request_id}", headers=PL).text.lower()
    for word in ("score", "rank", "relationship", "closeness", "popularity", "approved"):
        assert word not in text, word


# ---- the audit trail ----


def test_the_audit_trail_is_for_administrators_and_has_no_content(client: TestClient) -> None:
    request_id = pending(client)
    client.get(f"{BASE}/requests/{request_id}", headers=who("member", "m-other"))
    assert client.get(f"{BASE}/audit", headers=PL).status_code == 403
    events = client.get(f"{BASE}/audit", headers=who("admin", "a-admin")).json()["events"]
    assert {"allowed", "denied"} <= {e["outcome"] for e in events}
    assert request_id in {e["targetId"] for e in events}
    assert "合成データの検証対象" not in str(events)
    assert client.get(f"{BASE}/requests", headers=who("admin", "a-admin")).status_code == 403


def test_reviewing_your_own_request_is_forbidden_not_a_state_conflict(client: TestClient) -> None:
    created = client.post(f"{BASE}/requests", json=body(), headers=PL).json()
    request_id = created["request"]["requestId"]
    client.post(f"{BASE}/requests/{request_id}/submit", headers=PL)
    own = client.post(
        f"{BASE}/requests/{request_id}/record-agreement", json={"expectedRevision": 1}, headers=PL
    )
    assert own.status_code == 403
    assert own.json()["error"]["code"] == "DFI_ACTOR_NOT_PERMITTED"


# ---- options and sources ----

PEER = who("peer_reviewer", "m-peer")


def with_sources(client: TestClient, refs: list[str]) -> str:
    created = client.post(
        f"{BASE}/requests",
        json=body(
            "peer_design_review",
            sourceRefs=refs,
            options=["案A: 追加する", "案B: 見送る"],
        ),
        headers=PL,
    )
    assert created.status_code == 201, created.text
    request_id: str = created.json()["request"]["requestId"]
    assert client.post(f"{BASE}/requests/{request_id}/submit", headers=PL).status_code == 200
    return request_id


def test_the_source_list_is_what_the_caller_may_read(client: TestClient) -> None:
    member = client.get(f"{BASE}/sources", headers=MEMBER).json()["sources"]
    pl = client.get(f"{BASE}/sources", headers=PL).json()["sources"]
    assert [s["sourceId"] for s in member] == ["src-demo-procedure"]
    assert [s["sourceId"] for s in pl] == ["src-demo-procedure", "src-demo-risk-memo"]
    assert client.get(f"{BASE}/sources", headers=who("admin", "a")).status_code == 403


def test_options_and_only_readable_sources_reach_each_reader(client: TestClient) -> None:
    request_id = with_sources(client, ["src-demo-procedure", "src-demo-risk-memo"])
    peer = client.get(f"{BASE}/requests/{request_id}", headers=PEER)
    assert peer.status_code == 200
    data = peer.json()
    assert data["request"]["options"] == ["案A: 追加する", "案B: 見送る"]
    assert [s["sourceId"] for s in data["sources"]] == ["src-demo-procedure"]
    assert data["request"]["sourceRefs"] == ["src-demo-procedure"]
    assert "src-demo-risk-memo" not in peer.text and "リスク整理メモ" not in peer.text
    inbox = client.get(f"{BASE}/requests", headers=PEER)
    assert "src-demo-risk-memo" not in inbox.text and "リスク整理メモ" not in inbox.text
    own = client.get(f"{BASE}/requests/{request_id}", headers=PL).json()
    assert [s["sourceId"] for s in own["sources"]] == ["src-demo-procedure", "src-demo-risk-memo"]


def test_an_unreadable_and_a_missing_source_are_refused_identically(client: TestClient) -> None:
    answers = []
    for ref in ("src-demo-risk-memo", "src-does-not-exist"):
        response = client.post(f"{BASE}/requests", json=body(sourceRefs=[ref]), headers=MEMBER)
        assert response.status_code == 422
        answers.append(response.json()["error"])
    assert answers[0]["code"] == answers[1]["code"] == "DFI_SOURCE_NOT_AVAILABLE"
    assert answers[0]["message"] == answers[1]["message"]
    assert "src-demo-risk-memo" not in str(answers[0])
    assert client.get(f"{BASE}/requests", headers=MEMBER).json()["requests"] == []


def test_too_many_or_repeated_options_are_invalid(client: TestClient) -> None:
    for options in (["a"] * 2, [f"案{i}" for i in range(6)], [" "]):
        response = client.post(f"{BASE}/requests", json=body(options=options), headers=MEMBER)
        assert response.status_code == 422, options


# ---- work that can continue ----


def test_the_task_list_shows_what_may_continue_while_a_judgment_waits(client: TestClient) -> None:
    created = client.post(f"{BASE}/requests", json=body(taskRef="task-02"), headers=MEMBER)
    request_id = created.json()["request"]["requestId"]
    client.post(f"{BASE}/requests/{request_id}/submit", headers=MEMBER)
    tasks = {
        t["task"]["taskId"]: t for t in client.get(f"{BASE}/tasks", headers=MEMBER).json()["tasks"]
    }
    assert tasks["task-02"]["continuation"] == "waits_for_judgment"
    assert tasks["task-02"]["blocked"] is True
    assert tasks["task-02"]["pendingRequestId"] == request_id
    assert tasks["task-01"]["continuation"] == "no_pending_judgment"
    assert tasks["task-03"]["continuation"] == "unknown_dependency"
    assert tasks["task-03"]["blocked"] is True
    other = client.get(f"{BASE}/tasks", headers=who("member", "m-other")).json()["tasks"]
    assert {t["task"]["taskId"]: t["pendingRequestId"] for t in other}["task-02"] is None


def test_tasks_are_not_for_administrators_and_a_project_can_be_filtered(
    client: TestClient,
) -> None:
    assert client.get(f"{BASE}/tasks", headers=who("admin", "a")).status_code == 403
    nothing = client.get(f"{BASE}/tasks?project_ref=project-unknown", headers=MEMBER)
    assert nothing.json()["tasks"] == []


# ---- delegation ----

DEPUTY = who("peer_reviewer", "demo-peer-reviewer")


def test_the_demo_delegate_reviews_a_pl_request_and_the_record_names_the_delegation(
    client: TestClient,
) -> None:
    request_id = pending(client)
    assert client.get(f"{BASE}/requests/{request_id}", headers=PEER).status_code == 404
    view = client.get(f"{BASE}/requests/{request_id}", headers=DEPUTY).json()
    assert (view["canReview"], view["viaDelegation"]) == (True, "del-demo-1")
    done = client.post(
        f"{BASE}/requests/{request_id}/record-agreement",
        json={"expectedRevision": 1},
        headers=DEPUTY,
    )
    assert done.status_code == 200
    events = client.get(f"{BASE}/requests/{request_id}/history", headers=MEMBER).json()["events"]
    assert events[-1]["actorRef"] == "demo-peer-reviewer"
    assert events[-1]["delegationId"] == "del-demo-1"
    assert "不在" not in str(events)


def test_a_delegation_does_not_cover_a_request_kept_for_the_formal_route(
    client: TestClient,
) -> None:
    created = client.post(
        f"{BASE}/requests", json=body(riskFlags=["contract"]), headers=MEMBER
    ).json()["request"]["requestId"]
    client.post(f"{BASE}/requests/{created}/submit", headers=MEMBER)
    assert client.get(f"{BASE}/requests/{created}", headers=DEPUTY).status_code == 404


# ---- process analysis ----

SPONSOR = who("sponsor", "m-sponsor")


def test_the_analysis_route_does_not_exist_until_its_own_flag_is_on(client: TestClient) -> None:
    assert client.get(f"{BASE}/analytics", headers=PL).status_code == 404
    assert f"{BASE}/analytics" not in client.get("/openapi.json").json()["paths"]
    on = next(make_client(analytics=True))
    assert on.get(f"{BASE}/analytics", headers=PL).status_code == 200


def test_the_analysis_flag_alone_does_not_turn_dfi_on() -> None:
    only = next(make_client(dfi=False, analytics=True))
    assert only.get(f"{BASE}/analytics", headers=PL).status_code == 404
    assert only.get(f"{BASE}/requests", headers=PL).status_code == 404


def test_the_analysis_is_for_a_pl_or_a_sponsor_and_never_names_anyone() -> None:
    c = next(make_client(analytics=True))
    request_id = pending(c)
    c.post(
        f"{BASE}/requests/{request_id}/record-agreement", json={"expectedRevision": 1}, headers=PL
    )
    for allowed in (PL, SPONSOR):
        assert c.get(f"{BASE}/analytics", headers=allowed).status_code == 200
    for denied in (MEMBER, PEER, who("admin", "a-admin")):
        assert c.get(f"{BASE}/analytics", headers=denied).status_code == 403
    data = c.get(f"{BASE}/analytics", headers=PL).json()
    assert data["thresholdDecided"] is False and "合成データ専用" in data["notice"]
    [cell] = data["cells"]
    assert (cell["decisionType"], cell["submitted"], cell["recorded"]) == (
        "verification_scope_change",
        1,
        1,
    )
    assert "m-pl" not in str(data) and "m-requester" not in str(data)


def test_a_configured_minimum_hides_small_cells_over_http() -> None:
    c = next(make_client(analytics=True, min_cell=5))
    pending(c)
    data = c.get(f"{BASE}/analytics", headers=PL).json()
    assert data["thresholdDecided"] is True and data["minCell"] == 5 and data["notice"] is None
    [cell] = data["cells"]
    assert cell["suppressed"] is True and cell["submitted"] is None


def test_the_analysis_is_closed_in_production() -> None:
    prod = next(make_client(ApiEnvironment.PRODUCTION, analytics=True))
    assert prod.get(f"{BASE}/analytics", headers=PL).status_code == 401
