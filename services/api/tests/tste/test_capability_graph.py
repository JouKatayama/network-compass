"""ADR-015 Slice 1: the Capability Graph is a faithful, read-only view of one scenario."""

from collections.abc import Iterator
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.infrastructure.database import Base
from app.main import create_app
from app.settings import ApiEnvironment, ApiSettings
from app.tste.application.catalog import DISTRIBUTED_TEAM
from app.tste.domain.assets import AssetAvailability, blocked_ref
from app.tste.domain.capability_graph import (
    ALIAS_WARNING,
    ASSET_KINDS,
    BACKUP_WARNING,
    NODE_ORDER,
    EdgeType,
    EffectView,
    EvidenceStatus,
    GraphEdge,
    GraphNode,
    GraphProjection,
    NodeType,
    build_projection,
)
from app.tste.domain.dataset import TsteDataset
from app.tste.domain.enums import Purpose
from app.tste.domain.evaluation import SkillCoverageStatus
from app.tste.domain.generate import generate_scenarios
from app.tste.domain.models import CapabilityEvidence
from app.tste.domain.scenario import InterventionStatus, Scenario, ScenarioRun
from app.tste.domain.skill_map import SKILL_MAP_V1, SkillDictionary
from app.tste.fixtures.demo import AI_DESIGN, AS_OF, build_five_person_demo
from tests.tste.test_decisions import BASE, role
from tests.tste.test_schema_forbidden_fields import FORBIDDEN_TOKENS, tokens

DEMO = build_five_person_demo()
RUN = generate_scenarios(DEMO, AS_OF)


def project(
    dataset: TsteDataset = DEMO,
    run: ScenarioRun = RUN,
    index: int = 0,
    dictionary: SkillDictionary = SKILL_MAP_V1,
) -> GraphProjection:
    return build_projection(
        dataset=dataset,
        scenario=run.scenarios[index],
        as_of=AS_OF,
        run_id="run-test",
        snapshot_hash=run.metadata.snapshot_hash,
        rules_version=run.metadata.rules_version,
        dictionary=dictionary,
    )


def replace_evidence(dataset: TsteDataset, **changes: Any) -> TsteDataset:
    return dataset.model_copy(update=changes)


def run_of(dataset: TsteDataset) -> ScenarioRun:
    return generate_scenarios(dataset, AS_OF)


def evidence_nodes(graph: GraphProjection) -> dict[str, Any]:
    return {n.id: n for n in graph.nodes if n.type is NodeType.EVIDENCE}


# ---- the dictionary ----


def test_the_shipped_dictionary_is_versioned_and_empty() -> None:
    assert SKILL_MAP_V1.version == "skill-map-v1"
    assert SKILL_MAP_V1.aliases == {}
    assert SKILL_MAP_V1.canonical("TEC-AIDESIGN") == "TEC-AIDESIGN"


@pytest.mark.parametrize(
    "aliases",
    [{"TEC-LLM": "TEC-LLM"}, {"TEC-LLM": "TEC-GENAI", "TEC-GENAI": "TEC-AIDESIGN"}],
)
def test_a_dictionary_cannot_hold_self_aliases_or_chains(aliases: dict[str, str]) -> None:
    with pytest.raises(ValidationError):
        SkillDictionary(version="x", aliases=aliases)


# ---- faithful to the evaluation (AT-CG-06) ----


@pytest.mark.parametrize("index", range(len(RUN.scenarios)))
def test_every_status_is_copied_from_the_evaluation(index: int) -> None:
    scenario = RUN.scenarios[index]
    graph = project(index=index)
    assert graph.feasibility == scenario.evaluation.feasibility.value
    judged = {c.role_id: {s.skill_id: s for s in c.skills} for c in scenario.evaluation.coverage}
    for view in graph.roles:
        for skill in view.skills:
            expected = judged.get(view.role_id, {}).get(skill.skill_id)
            if expected is None:
                assert skill.coverage is SkillCoverageStatus.NOT_ASSIGNED
            else:
                assert skill.coverage is expected.status
                assert skill.verified_level == expected.verified_level
    edge_status = {
        (e.source, e.target): e.coverage for e in graph.edges if e.type is EdgeType.ROLE_NEEDS_SKILL
    }
    for view in graph.roles:
        for skill in view.skills:
            assert (
                edge_status[(f"role:{view.role_id}", f"skill:{skill.skill_id}")] is skill.coverage
            )


@pytest.mark.parametrize("index", range(len(RUN.scenarios)))
def test_a_role_shows_the_worst_result_it_has(index: int) -> None:
    scenario = RUN.scenarios[index]
    graph = project(index=index)
    order = ["failed", "requires_approval", "pending_confirmation", "passed"]
    for view in graph.roles:
        seen = [r.status.value for r in scenario.evaluation.results if r.role_id == view.role_id]
        expected = next((s for s in order if s in seen), None)
        assert (view.constraint_status.value if view.constraint_status else None) == expected


def test_a_role_nobody_holds_is_shown_as_unassigned_not_as_covered() -> None:
    thin = replace_evidence(
        DEMO,
        evidence=tuple(
            e.model_copy(update={"valid_until": date(2026, 1, 1)}) if e.person_id == "p-b" else e
            for e in DEMO.evidence
        ),
    )
    run = run_of(thin)
    unfilled = [
        (graph, view)
        for index in range(len(run.scenarios))
        for graph in [project(thin, run, index)]
        for view in graph.roles
        if view.assignee_id is None
    ]
    assert unfilled, "one of the scenarios should leave a role open"
    for graph, view in unfilled:
        assert view.constraint_status is None and view.assignee_label is None
        assert {s.coverage for s in view.skills} == {SkillCoverageStatus.NOT_ASSIGNED}
        assert {n.status for n in graph.nodes if n.id == f"role:{view.role_id}"} == {None}
        assert not [
            e
            for e in graph.edges
            if e.target == f"role:{view.role_id}" and e.source.startswith("person:")
        ]


def test_only_verified_evidence_is_linked_to_its_holder() -> None:
    stale = replace_evidence(
        DEMO,
        evidence=tuple(
            e.model_copy(update={"valid_until": date(2026, 1, 1)}) if e.person_id == "p-b" else e
            for e in DEMO.evidence
        ),
    )
    run = run_of(stale)
    checked = 0
    for index in range(len(run.scenarios)):
        graph = project(stale, run, index)
        status = {n.id: n.status for n in graph.nodes if n.type is NodeType.EVIDENCE}
        linked = {e.target for e in graph.edges if e.type is EdgeType.PERSON_HAS_VERIFIED_EVIDENCE}
        assert linked == {i for i, s in status.items() if s == EvidenceStatus.VERIFIED.value}
        checked += len(status) - len(linked)
    assert checked > 0, "the scenarios should include evidence that is not verified"


def test_support_belongs_to_the_role_it_was_requested_for() -> None:
    scenario = next(s for s in RUN.scenarios if s.support_plan)
    graph = project(index=RUN.scenarios.index(scenario))
    for view in graph.roles:
        assert {s.request_id for s in view.support} == {
            r.request_id for r in scenario.support_plan if r.role_id == view.role_id
        }
    assert any(view.support for view in graph.roles)
    assert any(
        view.role_id not in {r.role_id for r in scenario.support_plan} for view in graph.roles
    )


def test_the_same_inputs_give_the_same_projection_in_the_same_order() -> None:
    first, second = project(), project()
    assert first == second
    assert first.model_dump_json() == second.model_dump_json()
    nodes = [(NODE_ORDER[n.type], n.id) for n in first.nodes]
    assert nodes == sorted(nodes)
    edges = [(e.type.value, e.source, e.target) for e in first.edges]
    assert edges == sorted(edges)


def test_the_projection_carries_the_versions_and_a_synthetic_warning() -> None:
    graph = project()
    assert graph.projection_version == "capgraph-2"
    assert graph.taxonomy_version == "skill-map-v1"
    assert graph.rules_version == RUN.metadata.rules_version
    assert graph.snapshot_hash == RUN.metadata.snapshot_hash
    assert graph.data_class == "synthetic"
    assert any("架空データ" in w for w in graph.warnings)


# ---- evidence: unknown and expired are not "lacking" (AT-CG-03) ----


def coverage_of_evidence(graph: GraphProjection, evidence_status: EvidenceStatus) -> set[Any]:
    """The coverage of every skill that rests on evidence in the given state."""
    ids = {
        n.id.removeprefix("evidence:")
        for n in graph.nodes
        if n.type is NodeType.EVIDENCE and n.status == evidence_status.value
    }
    return {s.coverage for v in graph.roles for s in v.skills if ids & set(s.evidence_ids)}


def test_expired_evidence_is_shown_as_expired_and_the_skill_stays_unconfirmed() -> None:
    stale = replace_evidence(
        DEMO,
        evidence=tuple(
            e.model_copy(update={"valid_until": date(2026, 1, 1)}) if e.person_id == "p-b" else e
            for e in DEMO.evidence
        ),
    )
    run = run_of(stale)
    found: set[Any] = set()
    for index in range(len(run.scenarios)):
        found |= coverage_of_evidence(project(stale, run, index), EvidenceStatus.EXPIRED)
    assert found == {SkillCoverageStatus.UNCONFIRMED}


def test_an_unknown_level_is_shown_as_unknown_and_never_as_a_shortfall() -> None:
    found: set[Any] = set()
    shown = 0
    for index in range(len(RUN.scenarios)):
        graph = project(index=index)
        found |= coverage_of_evidence(graph, EvidenceStatus.UNKNOWN)
        shown += sum(1 for n in evidence_nodes(graph).values() if n.status == "unknown")
    assert shown > 0
    assert found == {SkillCoverageStatus.UNCONFIRMED}


# ---- what may be shown ----


def test_evidence_not_allowed_for_this_purpose_leaves_no_trace() -> None:
    hidden = replace_evidence(
        DEMO,
        evidence=tuple(
            e.model_copy(update={"allowed_purposes": (Purpose.EXPERT_SUPPORT,)})
            if e.evidence_id == "ev-a-cust"
            else e
            for e in DEMO.evidence
        ),
    )
    run = run_of(hidden)
    for index in range(len(run.scenarios)):
        assert "ev-a-cust" not in project(hidden, run, index).model_dump_json()


def test_a_withdrawn_support_offer_is_not_shown() -> None:
    scenario = next(s for s in RUN.scenarios if s.support_plan)
    index = RUN.scenarios.index(scenario)
    assert any(n.type is NodeType.SUPPORT_OFFER for n in project(index=index).nodes)
    withdrawn = replace_evidence(
        DEMO,
        support_offers=tuple(o.model_copy(update={"revoked": True}) for o in DEMO.support_offers),
    )
    graph = project(withdrawn, index=index)
    assert not [n for n in graph.nodes if n.type is NodeType.SUPPORT_OFFER]
    assert all(not v.support for v in graph.roles)


def test_support_that_nobody_accepted_is_never_shown_as_accepted() -> None:
    scenario = next(s for s in RUN.scenarios if s.support_plan)
    graph = project(index=RUN.scenarios.index(scenario))
    statuses = {
        e.support_status.value
        for e in graph.edges
        if e.type is EdgeType.ROLE_NEEDS_SUPPORT
        if e.support_status
    }
    assert statuses == {r.acceptance_status.value for r in scenario.support_plan}
    assert "accepted" not in statuses


def test_people_are_only_linked_to_their_role_and_their_evidence() -> None:
    graph = project()
    kinds = {n.id: n.type for n in graph.nodes}
    for edge in graph.edges:
        assert not (kinds[edge.source] is NodeType.PERSON and kinds[edge.target] is NodeType.PERSON)
        if kinds[edge.source] is NodeType.PERSON:
            assert edge.type in (
                EdgeType.PERSON_ASSIGNED_TO_ROLE,
                EdgeType.PERSON_HAS_VERIFIED_EVIDENCE,
            )
    assigned = {a.person_id for a in RUN.scenarios[0].proposal.assignments}
    assert {n.id for n in graph.nodes if n.type is NodeType.PERSON} == {
        f"person:{p}" for p in assigned
    }


def test_the_projection_has_no_score_rank_or_relationship_vocabulary() -> None:
    names = (
        [e.value for e in EdgeType]
        + [t.value for t in NodeType]
        + list(GraphProjection.model_fields)
        + list(GraphNode.model_fields)
        + list(GraphEdge.model_fields)
    )
    assert [n for n in names if tokens(n) & FORBIDDEN_TOKENS] == []


def test_a_person_private_declaration_never_reaches_the_projection() -> None:
    text = project().model_dump_json()
    assert "AI設計の経験を積みたい" not in text


# ---- aliases (AT-CG-02) ----


def with_alias_evidence() -> TsteDataset:
    extra = CapabilityEvidence(
        evidence_id="ev-c-llm",
        person_id="p-c",
        skill_id="TEC-LLM",
        level="L4",  # type: ignore[arg-type]
        provenance="社内レビュー（架空）",
        verified_by="p-a",
        verified_at=date(2026, 5, 1),
        valid_until=date(2027, 5, 1),
    )
    return replace_evidence(DEMO, evidence=(*DEMO.evidence, extra))


def ai_design_view(graph: GraphProjection) -> list[Any]:
    return [s for v in graph.roles for s in v.skills if s.skill_id == AI_DESIGN]


def test_an_alias_is_shown_but_never_changes_a_judgement() -> None:
    dataset = with_alias_evidence()
    run = run_of(dataset)
    index = next(
        i
        for i, s in enumerate(run.scenarios)
        if any(
            a.role_id == "role-ai-design" and a.person_id == "p-c" for a in s.proposal.assignments
        )
    )
    plain = project(dataset, run, index)
    mapped = project(
        dataset, run, index, SkillDictionary(version="t", aliases={"TEC-LLM": AI_DESIGN})
    )

    assert "evidence:ev-c-llm" not in {n.id for n in plain.nodes}
    assert "evidence:ev-c-llm" in {n.id for n in mapped.nodes}
    assert ALIAS_WARNING in mapped.warnings and ALIAS_WARNING not in plain.warnings
    assert [s.coverage for s in ai_design_view(mapped)] == [
        s.coverage for s in ai_design_view(plain)
    ]
    assert [s.verified_level for s in ai_design_view(mapped)] == [
        s.verified_level for s in ai_design_view(plain)
    ]


def test_a_related_skill_without_an_alias_never_appears() -> None:
    dataset = with_alias_evidence()
    run = run_of(dataset)
    for index in range(len(run.scenarios)):
        assert "ev-c-llm" not in project(dataset, run, index).model_dump_json()


# ---- the API: flag, roles, errors ----


def make_client(*, graph: bool, v3: bool = False) -> Iterator[TestClient]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    app = create_app(
        settings=ApiSettings(
            environment=ApiEnvironment.TEST, tste_capability_graph=graph, tste_v3_scenarios=v3
        ),
        session_factory=sessionmaker(engine, expire_on_commit=False),
    )
    with TestClient(app) as client:
        yield client
    engine.dispose()


@pytest.fixture
def on() -> Iterator[TestClient]:
    yield from make_client(graph=True)


@pytest.fixture
def off() -> Iterator[TestClient]:
    yield from make_client(graph=False)


def new_run(client: TestClient) -> dict[str, Any]:
    response = client.post(f"{BASE}/datasets/demo-five/scenarios", json={}, headers=role("pl"))
    assert response.status_code == 201
    body: dict[str, Any] = response.json()
    return body


def graph_url(run_id: str, scenario_id: str) -> str:
    return f"{BASE}/scenarios/{run_id}/capability-graph?scenarioId={scenario_id}"


def test_with_the_flag_off_the_route_does_not_exist(off: TestClient) -> None:
    run = new_run(off)
    sid = run["run"]["scenarios"][0]["scenarioId"]
    for who in ("pl", "member", "admin"):
        assert off.get(graph_url(run["runId"], sid), headers=role(who)).status_code == 404
    assert (
        "/api/v1/tste/scenarios/{run_id}/capability-graph"
        not in off.get("/openapi.json").json()["paths"]
    )


def test_with_the_flag_on_the_route_is_documented(on: TestClient) -> None:
    paths = on.get("/openapi.json").json()["paths"]
    assert "/api/v1/tste/scenarios/{run_id}/capability-graph" in paths


def test_the_flag_changes_nothing_else_about_a_run(on: TestClient, off: TestClient) -> None:
    a, b = new_run(on)["run"], new_run(off)["run"]
    assert a["metadata"]["snapshotHash"] == b["metadata"]["snapshotHash"]
    assert [s["scenarioId"] for s in a["scenarios"]] == [s["scenarioId"] for s in b["scenarios"]]


@pytest.mark.parametrize("who", ["pl", "staffing"])
def test_decision_makers_can_read_the_graph(on: TestClient, who: str) -> None:
    run = new_run(on)
    sid = run["run"]["scenarios"][0]["scenarioId"]
    response = on.get(graph_url(run["runId"], sid), headers=role(who))
    assert response.status_code == 200
    body = response.json()
    assert body["runId"] == run["runId"] and body["scenarioId"] == sid
    assert body["snapshotHash"] == run["run"]["metadata"]["snapshotHash"]
    assert body["rulesVersion"] == run["run"]["metadata"]["rulesVersion"]
    assert body["dataClass"] == "synthetic"


@pytest.mark.parametrize("who", ["member", "tno_hr", "admin"])
def test_other_roles_are_refused_and_cannot_tell_whether_the_run_exists(
    on: TestClient, who: str
) -> None:
    run = new_run(on)
    sid = run["run"]["scenarios"][0]["scenarioId"]
    real = on.get(graph_url(run["runId"], sid), headers=role(who))
    missing = on.get(graph_url("run-does-not-exist", "S-NOPE"), headers=role(who))
    assert real.status_code == missing.status_code == 403

    def without_request_id(response: Any) -> dict[str, Any]:
        return {k: v for k, v in response.json()["error"].items() if k != "requestId"}

    assert without_request_id(real) == without_request_id(missing)


def test_reading_and_refusal_are_audited_without_content(on: TestClient) -> None:
    run = new_run(on)
    sid = run["run"]["scenarios"][0]["scenarioId"]
    on.get(graph_url(run["runId"], sid), headers=role("pl"))
    on.get(graph_url(run["runId"], sid), headers=role("member"))
    events = on.get(f"{BASE}/audit?limit=50", headers=role("admin")).json()["events"]
    graph_events = [e for e in events if e.get("detail") == "capability_graph"]
    assert {(e["actorRole"], e["outcome"]) for e in graph_events} == {
        ("pl", "allowed"),
        ("member", "denied"),
    }
    assert all(e["action"] == "view_run" and e["runId"] == run["runId"] for e in graph_events)


def test_errors_for_a_missing_run_scenario_or_parameter(on: TestClient) -> None:
    run = new_run(on)
    assert on.get(graph_url("run-nope", "S-1"), headers=role("pl")).status_code == 404
    assert on.get(graph_url(run["runId"], "S-nope"), headers=role("pl")).status_code == 404
    assert (
        on.get(f"{BASE}/scenarios/{run['runId']}/capability-graph", headers=role("pl")).status_code
        == 422
    )


def test_the_same_request_returns_the_same_body(on: TestClient) -> None:
    run = new_run(on)
    sid = run["run"]["scenarios"][0]["scenarioId"]
    first = on.get(graph_url(run["runId"], sid), headers=role("pl"))
    second = on.get(graph_url(run["runId"], sid), headers=role("pl"))
    assert first.content == second.content


def test_the_api_body_matches_the_projection_built_directly(on: TestClient) -> None:
    run = new_run(on)
    scenario = run["run"]["scenarios"][0]
    body = on.get(graph_url(run["runId"], scenario["scenarioId"]), headers=role("pl")).json()
    direct = build_projection(
        dataset=DEMO,
        scenario=Scenario.model_validate(scenario),
        as_of=AS_OF,
        run_id=run["runId"],
        snapshot_hash=run["run"]["metadata"]["snapshotHash"],
        rules_version=run["run"]["metadata"]["rulesVersion"],
    )
    assert body == direct.model_dump(mode="json", by_alias=True)


def test_the_api_response_carries_no_private_text_or_scoring_keys(on: TestClient) -> None:
    run = new_run(on)
    sid = run["run"]["scenarios"][0]["scenarioId"]
    response = on.get(graph_url(run["runId"], sid), headers=role("pl"))
    assert "AI設計の経験を積みたい" not in response.text

    def keys(value: Any) -> set[str]:
        if isinstance(value, dict):
            return set(value) | {k for v in value.values() for k in keys(v)}
        if isinstance(value, list):
            return {k for v in value for k in keys(v)}
        return set()

    assert [k for k in keys(response.json()) if tokens(k) & FORBIDDEN_TOKENS] == []


def test_every_kind_of_scenario_can_be_read_and_none_leaks_a_restricted_asset() -> None:
    for client in make_client(graph=True, v3=True):
        run = new_run(client)
        purposes = {p for s in run["run"]["scenarios"] for p in s["purposes"]}
        assert {"opportunity", "resilience", "realign"} <= purposes
        for scenario in run["run"]["scenarios"]:
            response = client.get(
                graph_url(run["runId"], scenario["scenarioId"]), headers=role("pl")
            )
            assert response.status_code == 200, scenario["purposes"]
            assert "asset-restricted-proposal" not in response.text
            assert "顧客X向け提案書" not in response.text


# ---- Slice 2: S4 to S6, assets, working-style changes and stand-ins -----------------------------

RUN_ALL = generate_scenarios(
    DEMO, AS_OF, current_team=DISTRIBUTED_TEAM, realign=True, extended=True
)


def pick(purpose: str) -> tuple[GraphProjection, Scenario]:
    index = next(
        i for i, s in enumerate(RUN_ALL.scenarios) if purpose in [p.value for p in s.purposes]
    )
    scenario = RUN_ALL.scenarios[index]
    graph = build_projection(
        dataset=DEMO,
        scenario=scenario,
        as_of=AS_OF,
        run_id="run-test",
        snapshot_hash=RUN_ALL.metadata.snapshot_hash,
        rules_version=RUN_ALL.metadata.rules_version,
    )
    return graph, scenario


@pytest.mark.parametrize("index", range(len(RUN_ALL.scenarios)))
def test_every_kind_of_scenario_keeps_the_statuses_of_its_evaluation(index: int) -> None:
    scenario = RUN_ALL.scenarios[index]
    graph = build_projection(
        dataset=DEMO,
        scenario=scenario,
        as_of=AS_OF,
        run_id="run-test",
        snapshot_hash="h",
        rules_version="v",
    )
    judged = {c.role_id: {s.skill_id: s for s in c.skills} for c in scenario.evaluation.coverage}
    assert graph.feasibility == scenario.evaluation.feasibility.value
    for view in graph.roles:
        for skill in view.skills:
            assert skill.coverage is judged[view.role_id][skill.skill_id].status


def test_a_realign_scenario_keeps_the_team_and_never_shows_a_pending_change_as_done() -> None:
    graph, scenario = pick("realign")
    assert {n.id for n in graph.nodes if n.type is NodeType.PERSON} == {
        f"person:{a.person_id}" for a in DISTRIBUTED_TEAM.assignments
    }
    assert [(i.intervention_id, i.status) for i in graph.interventions] == [
        (i.intervention_id, i.status) for i in scenario.interventions
    ]
    assert any(i.status is InterventionStatus.PENDING_APPROVAL for i in graph.interventions)
    assert graph.feasibility != "feasible"
    node_status = {n.id: n.status for n in graph.nodes if n.type is NodeType.INTERVENTION}
    assert node_status == {
        f"intervention:{i.intervention_id}": i.status.value for i in scenario.interventions
    }
    assert len(
        [e for e in graph.edges if e.type is EdgeType.INTERVENTION_MODIFIES_TASK_OR_REVIEW]
    ) == len(scenario.interventions)


def test_expected_effects_are_a_direction_and_a_confidence_never_a_number() -> None:
    graph, scenario = pick("realign")
    assert set(EffectView.model_fields) == {"metric", "direction", "confidence"}
    assert graph.expected_effects
    assert {(e.metric, e.direction, e.confidence) for e in graph.expected_effects} == {
        (e.metric, e.direction, e.confidence) for e in scenario.expected_effects
    }
    assert {e.confidence for e in graph.expected_effects} == {"hypothesis"}


def test_a_restricted_asset_leaves_only_an_anonymous_reference() -> None:
    graph, scenario = pick("realign")
    restricted = next(a for a in DEMO.assets if a.asset_id == "asset-restricted-proposal")
    text = graph.model_dump_json()
    assert restricted.asset_id not in text and restricted.name not in text
    assert graph.blocked_asset_refs == (blocked_ref(restricted.asset_id),)
    assert graph.blocked_asset_refs == tuple(sorted(b.ref for b in scenario.blocked_assets))


def test_assets_are_shown_as_what_they_are_and_never_as_more_usable_than_they_are() -> None:
    graph, _ = pick("realign")
    shown = [a for v in graph.roles for a in v.assets]
    assert {a.availability for a in shown} >= {
        AssetAvailability.USABLE,
        AssetAvailability.REQUIRES_APPROVAL,
        AssetAvailability.PENDING_CONFIRMATION,
    }
    assert {n.id: n.status for n in graph.nodes if n.type is NodeType.ASSET} == {
        f"asset:{a.asset_id}": a.availability.value for a in shown
    }
    assert len(shown) == len([i for i in graph.interventions if i.kind in ASSET_KINDS])


def test_the_opportunity_scenario_lists_the_assets_it_counts() -> None:
    graph, scenario = pick("opportunity")
    assert scenario.opportunity is not None and graph.opportunity == scenario.opportunity
    assert {a.asset_id for v in graph.roles for a in v.assets}
    assert len({a.asset_id for v in graph.roles for a in v.assets}) == (
        scenario.opportunity.asset_reuse_count
    )


def test_stand_ins_are_proposals_nobody_has_agreed_to_and_change_no_judgement() -> None:
    graph, scenario = pick("resilience")
    assert scenario.proposal.backups and graph.resilience == scenario.resilience
    assert {(v.role_id, b.person_id) for v in graph.roles for b in v.backups} == {
        (b.role_id, b.person_id) for b in scenario.proposal.backups
    }
    assert {b.agreement for v in graph.roles for b in v.backups} == {"pending"}
    assert BACKUP_WARNING in graph.warnings
    assert {(e.source, e.target) for e in graph.edges if e.type is EdgeType.BACKUP_FOR_ROLE} == {
        (f"person:{b.person_id}", f"role:{b.role_id}") for b in scenario.proposal.backups
    }
    roles = {r.role_id: r for r in DEMO.roles}
    for view in graph.roles:
        wanted = {s.skill_id for s in roles[view.role_id].required_skills}
        for b in view.backups:
            assert set(b.evidence_ids) == {
                e.evidence_id
                for e in DEMO.evidence
                if e.person_id == b.person_id and e.skill_id in wanted
            }
    assert any(b.evidence_ids for v in graph.roles for b in v.backups)

    bare = scenario.model_copy(
        update={"proposal": scenario.proposal.model_copy(update={"backups": ()})}
    )
    without = build_projection(
        dataset=DEMO,
        scenario=bare,
        as_of=AS_OF,
        run_id="run-test",
        snapshot_hash=RUN_ALL.metadata.snapshot_hash,
        rules_version=RUN_ALL.metadata.rules_version,
    )

    def judgement(g: GraphProjection) -> list[tuple[Any, ...]]:
        return [
            (
                v.role_id,
                v.assignee_id,
                v.constraint_status,
                [(s.skill_id, s.coverage) for s in v.skills],
            )
            for v in g.roles
        ]

    assert judgement(graph) == judgement(without)
    assert graph.feasibility == without.feasibility
    kinds = {n.id: n.type for n in graph.nodes}
    for e in graph.edges:
        if e.type is EdgeType.BACKUP_FOR_ROLE:
            assert kinds[e.source] is NodeType.PERSON and kinds[e.target] is NodeType.ROLE


def test_a_stand_in_is_never_shown_as_the_person_holding_the_role() -> None:
    graph, scenario = pick("resilience")
    holders = {a.role_id: a.person_id for a in scenario.proposal.assignments}
    for view in graph.roles:
        assert view.assignee_id == holders.get(view.role_id)
        assert view.assignee_id not in {b.person_id for b in view.backups}
