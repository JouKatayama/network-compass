"""ADR-015 Slice 4 (CG-05): what could cover each gap, taken only from what the run holds."""

import json
from itertools import permutations
from typing import Any

import pytest

from app.tste.application.catalog import DISTRIBUTED_TEAM
from app.tste.domain.assets import AssetAvailability
from app.tste.domain.capability_graph import (
    EvidenceStatus,
    GraphProjection,
    build_projection,
)
from app.tste.domain.capability_plan import (
    NOT_JUDGED_WARNING,
    REVIEW_KINDS,
    ComplementKind,
    ComplementPlan,
    plan_complements,
)
from app.tste.domain.dataset import TsteDataset
from app.tste.domain.evaluation import SkillCoverageStatus
from app.tste.domain.generate import generate_scenarios
from app.tste.domain.scenario import Scenario
from app.tste.fixtures.demo import AS_OF, build_five_person_demo
from tests.tste.test_capability_graph import make_client, new_run
from tests.tste.test_decisions import BASE, role
from tests.tste.test_schema_forbidden_fields import FORBIDDEN_TOKENS, tokens

DEMO = build_five_person_demo()
RUN = generate_scenarios(DEMO, AS_OF, current_team=DISTRIBUTED_TEAM, realign=True, extended=True)


def graph_of(
    scenario: Scenario, run_id: str = "run-test", dataset: TsteDataset = DEMO
) -> GraphProjection:
    return build_projection(
        dataset=dataset,
        scenario=scenario,
        as_of=AS_OF,
        run_id=run_id,
        snapshot_hash=RUN.metadata.snapshot_hash,
        rules_version=RUN.metadata.rules_version,
    )


GRAPHS = [graph_of(s) for s in RUN.scenarios]
PLANS = [plan_complements(g, GRAPHS) for g in GRAPHS]

# In the demo, the only person with verified evidence for the customer role (p-a) already holds
# 16 of their 20 hours in the S5 team, so they are no stand-in for its 10 hours (ADR-025, v10
# AT-R09). This copy gives p-a the room, so a verified stand-in exists to test the plan with.
ROOMY = DEMO.model_copy(
    update={
        "capacity": tuple(
            c.model_copy(update={"available_hours_per_week": 30.0}) if c.person_id == "p-a" else c
            for c in DEMO.capacity
        )
    }
)
ROOMY_RUN = generate_scenarios(
    ROOMY, AS_OF, current_team=DISTRIBUTED_TEAM, realign=True, extended=True
)
ROOMY_GRAPHS = [graph_of(s, dataset=ROOMY) for s in ROOMY_RUN.scenarios]
INDEXES = range(len(GRAPHS))
REVIEW_VALUES = {k.value for k in REVIEW_KINDS}
EXTRA_WORDS = {"score", "best", "recommend", "recommended", "priority", "match", "fit"}


def purpose_index(purpose: str) -> int:
    return next(i for i, s in enumerate(RUN.scenarios) if purpose in [p.value for p in s.purposes])


def held_by(graph: GraphProjection) -> set[tuple[ComplementKind, str]]:
    """Everything a projection holds that a plan is allowed to point at."""
    held: set[tuple[ComplementKind, str]] = set()
    for view in graph.roles:
        held |= {(ComplementKind.SUPPORT, s.offer_id) for s in view.support}
        held |= {(ComplementKind.ASSET, a.asset_id) for a in view.assets}
        held |= {(ComplementKind.BACKUP, b.person_id) for b in view.backups}
    held |= {(ComplementKind.REVIEW, i.intervention_id) for i in graph.interventions}
    return held


# ---- the gaps are exactly the skills the scenario does not fully meet ----


@pytest.mark.parametrize("index", INDEXES)
def test_the_gaps_are_exactly_the_skills_that_are_not_fully_met(index: int) -> None:
    graph, plan = GRAPHS[index], PLANS[index]
    expected = [
        (view.role_id, skill.skill_id, skill.coverage)
        for view in graph.roles
        for skill in view.skills
        if skill.coverage is not SkillCoverageStatus.MET
    ]
    assert [(g.role_id, g.skill_id, g.coverage) for g in plan.gaps] == expected
    assert all(g.coverage is not SkillCoverageStatus.MET for g in plan.gaps)


@pytest.mark.parametrize("index", INDEXES)
def test_a_gap_copies_what_the_scenario_judged(index: int) -> None:
    graph, plan = GRAPHS[index], PLANS[index]
    skills = {(v.role_id, s.skill_id): (v, s) for v in graph.roles for s in v.skills}
    for gap in plan.gaps:
        view, skill = skills[(gap.role_id, gap.skill_id)]
        assert gap.role_title == view.title
        assert (gap.required_level, gap.severity, gap.verified_level) == (
            skill.required_level,
            skill.severity,
            skill.verified_level,
        )
    assert (plan.feasibility, plan.scenario_id) == (graph.feasibility, graph.scenario_id)
    assert plan.snapshot_hash == graph.snapshot_hash and plan.rules_version == graph.rules_version
    assert plan.data_class == "synthetic"


def test_a_scenario_with_nothing_missing_has_an_empty_plan() -> None:
    full = GRAPHS[0].model_copy(
        update={
            "roles": tuple(
                view.model_copy(
                    update={
                        "skills": tuple(
                            s.model_copy(update={"coverage": SkillCoverageStatus.MET})
                            for s in view.skills
                        )
                    }
                )
                for view in GRAPHS[0].roles
            )
        }
    )
    plan = plan_complements(full, GRAPHS)
    assert plan.gaps == () and plan.gaps_without_any_complement == 0


# ---- nothing is invented: every complement is something the run holds ----


@pytest.mark.parametrize("index", INDEXES)
def test_every_complement_here_is_held_by_this_scenario(index: int) -> None:
    held = held_by(GRAPHS[index])
    for gap in PLANS[index].gaps:
        for complement in gap.here:
            assert (complement.kind, complement.ref) in held


@pytest.mark.parametrize("index", INDEXES)
def test_every_complement_elsewhere_is_held_by_that_other_scenario_and_not_here(
    index: int,
) -> None:
    by_scenario = {g.scenario_id: held_by(g) for g in GRAPHS}
    for gap in PLANS[index].gaps:
        here = {(c.kind, c.ref) for c in gap.here}
        for other in gap.elsewhere:
            key = (other.complement.kind, other.complement.ref)
            assert other.scenario_id != PLANS[index].scenario_id
            assert key in by_scenario[other.scenario_id]
            assert key not in here


def roomy_index(purpose: str) -> int:
    return next(
        i for i, s in enumerate(ROOMY_RUN.scenarios) if purpose in [p.value for p in s.purposes]
    )


def test_the_plan_finds_what_the_other_scenarios_hold_for_the_same_gap() -> None:
    plans = [plan_complements(g, ROOMY_GRAPHS) for g in ROOMY_GRAPHS]
    balanced = plans[roomy_index("balanced")]
    customer = next(g for g in balanced.gaps if g.role_id == "role-customer")
    assert customer.here == ()
    kinds = {o.complement.kind for o in customer.elsewhere}
    assert {ComplementKind.ASSET, ComplementKind.BACKUP} <= kinds
    assert {o.scenario_id for o in customer.elsewhere} <= {g.scenario_id for g in ROOMY_GRAPHS}


def test_a_stand_in_without_the_hours_is_not_offered_for_the_gap() -> None:
    balanced = PLANS[purpose_index("balanced")]
    customer = next(g for g in balanced.gaps if g.role_id == "role-customer")
    assert ComplementKind.ASSET in {o.complement.kind for o in customer.elsewhere}
    assert ComplementKind.BACKUP not in {o.complement.kind for o in customer.elsewhere}
    resilience = RUN.scenarios[purpose_index("resilience")]
    assert ("role-customer", "p-a") not in {
        (b.role_id, b.person_id) for b in resilience.proposal.backups
    }


def test_a_gap_nobody_can_cover_is_counted_and_not_papered_over() -> None:
    focal = GRAPHS[purpose_index("balanced")]
    plan = plan_complements(focal, [focal])
    assert plan.gaps and all(g.elsewhere == () for g in plan.gaps)
    assert plan.gaps_without_any_complement == sum(1 for g in plan.gaps if not g.here)
    assert plan.gaps_without_any_complement == len(plan.gaps)


@pytest.mark.parametrize("index", INDEXES)
def test_the_count_of_uncovered_gaps_matches_the_gaps(index: int) -> None:
    plan = PLANS[index]
    assert plan.gaps_without_any_complement == sum(
        1 for g in plan.gaps if not g.here and not g.elsewhere
    )


# ---- a complement is shown in the state it is really in ----


@pytest.mark.parametrize("index", INDEXES)
def test_support_assets_and_stand_ins_keep_their_own_state(index: int) -> None:
    graph = GRAPHS[index]
    support = {s.offer_id: s.status.value for v in graph.roles for s in v.support}
    assets = {a.asset_id: a.availability.value for v in graph.roles for a in v.assets}
    for gap in PLANS[index].gaps:
        for complement in gap.here:
            if complement.kind is ComplementKind.SUPPORT:
                assert complement.status == support[complement.ref]
            if complement.kind is ComplementKind.ASSET:
                assert complement.status == assets[complement.ref]
                assert complement.status != AssetAvailability.BLOCKED.value
            if complement.kind is ComplementKind.BACKUP:
                assert complement.status == "pending"


def test_support_nobody_accepted_is_never_shown_as_accepted() -> None:
    statuses = {
        c.status
        for plan in PLANS
        for gap in plan.gaps
        for c in gap.here
        if c.kind is ComplementKind.SUPPORT
    }
    assert "pending" in statuses
    accepted = {
        s.offer_id
        for g in GRAPHS
        for v in g.roles
        for s in v.support
        if s.status.value == "accepted"
    }
    for plan in PLANS:
        for gap in plan.gaps:
            for c in gap.here:
                if c.kind is ComplementKind.SUPPORT and c.status == "accepted":
                    assert c.ref in accepted


def test_a_stand_in_is_offered_only_on_verified_evidence_for_that_skill() -> None:
    focal = ROOMY_GRAPHS[roomy_index("resilience")]
    with_stand_in = plan_complements(focal, [focal])
    offered = [c for g in with_stand_in.gaps for c in g.here if c.kind is ComplementKind.BACKUP]
    assert offered

    def stale(node: Any) -> Any:
        if node.evidence is None:
            return node
        evidence = node.evidence.model_copy(update={"status": EvidenceStatus.EXPIRED})
        return node.model_copy(update={"evidence": evidence})

    expired = focal.model_copy(update={"nodes": tuple(stale(n) for n in focal.nodes)})
    after = plan_complements(expired, [expired])
    assert [c for g in after.gaps for c in g.here if c.kind is ComplementKind.BACKUP] == []


def test_a_review_is_a_role_level_complement_of_that_role_or_of_the_whole_team() -> None:
    focal = GRAPHS[purpose_index("realign")]
    plan = plan_complements(focal, [focal])
    reviews = {c.ref for g in plan.gaps for c in g.here if c.kind is ComplementKind.REVIEW}
    assert reviews
    by_id = {i.intervention_id: i for i in focal.interventions}
    for gap in plan.gaps:
        for c in gap.here:
            if c.kind is ComplementKind.REVIEW:
                assert by_id[c.ref].role_id in (None, gap.role_id)


# ---- a complement belongs to the skill it covers, not to the whole role ----

OTHER_SKILL = "X-OTHER-SKILL"


def with_extra_gap(graph: GraphProjection, role_id: str) -> GraphProjection:
    """The same projection, plus one more unconfirmed skill in one role that nothing covers."""

    def widen(view: Any) -> Any:
        if view.role_id != role_id:
            return view
        extra = view.skills[0].model_copy(
            update={
                "skill_id": OTHER_SKILL,
                "coverage": SkillCoverageStatus.UNCONFIRMED,
                "verified_level": None,
                "evidence_ids": (),
            }
        )
        return view.model_copy(update={"skills": (*view.skills, extra)})

    return graph.model_copy(update={"roles": tuple(widen(v) for v in graph.roles)})


def gap_of(plan: ComplementPlan, role_id: str, skill_id: str) -> Any:
    return next(g for g in plan.gaps if (g.role_id, g.skill_id) == (role_id, skill_id))


def test_support_covers_only_the_skill_its_offer_is_for() -> None:
    focal = GRAPHS[purpose_index("delivery")]
    role_id = next(v.role_id for v in focal.roles if v.support)
    wider = with_extra_gap(focal, role_id)
    plan = plan_complements(wider, [wider])
    covered = {c.ref for g in plan.gaps if g.role_id == role_id for c in g.here}
    assert any(c.kind is ComplementKind.SUPPORT for g in plan.gaps for c in g.here)
    assert gap_of(plan, role_id, OTHER_SKILL).here == ()
    assert covered


def test_an_asset_covers_only_the_skill_it_fits() -> None:
    focal = GRAPHS[purpose_index("opportunity")]
    role_id = next(v.role_id for v in focal.roles if v.assets)
    wider = with_extra_gap(focal, role_id)
    plan = plan_complements(wider, [wider])
    assert any(c.kind is ComplementKind.ASSET for g in plan.gaps for c in g.here)
    assert gap_of(plan, role_id, OTHER_SKILL).here == ()


def test_a_stand_in_is_offered_only_for_a_skill_their_verified_evidence_is_about() -> None:
    focal = ROOMY_GRAPHS[roomy_index("resilience")]
    role_id = next(v.role_id for v in focal.roles if v.backups)
    wider = with_extra_gap(focal, role_id)
    plan = plan_complements(wider, [wider])
    assert any(c.kind is ComplementKind.BACKUP for g in plan.gaps for c in g.here)
    assert gap_of(plan, role_id, OTHER_SKILL).here == ()


def test_a_review_for_one_role_is_not_offered_to_another() -> None:
    focal = GRAPHS[purpose_index("realign")]
    review = next(i for i in focal.interventions if i.kind.value in REVIEW_VALUES)
    moved = focal.model_copy(
        update={
            "interventions": tuple(
                i.model_copy(update={"role_id": "role-somewhere-else"})
                if i.intervention_id == review.intervention_id
                else i
                for i in focal.interventions
            )
        }
    )
    plan = plan_complements(moved, [moved])
    assert review.intervention_id not in {c.ref for g in plan.gaps for c in g.here}
    for gap in plan.gaps:
        for c in gap.here:
            if c.kind is ComplementKind.REVIEW:
                assert c.ref != review.intervention_id


# ---- the plan changes nothing and ranks nothing ----


def test_the_same_inputs_give_the_same_plan_whatever_order_the_others_come_in() -> None:
    focal = GRAPHS[purpose_index("balanced")]
    expected = plan_complements(focal, GRAPHS)
    for order in permutations(GRAPHS, 3):
        assert plan_complements(focal, list(order) + GRAPHS) == expected
    assert plan_complements(focal, list(reversed(GRAPHS))) == expected


def test_building_a_plan_leaves_every_projection_as_it_was() -> None:
    before = [g.model_dump_json() for g in GRAPHS]
    for g in GRAPHS:
        plan_complements(g, GRAPHS)
    assert [g.model_dump_json() for g in GRAPHS] == before


@pytest.mark.parametrize("index", INDEXES)
def test_complements_are_listed_in_a_fixed_order_with_no_rank(index: int) -> None:
    order = {k: i for i, k in enumerate(ComplementKind)}
    for gap in PLANS[index].gaps:
        keys = [(order[c.kind], c.ref) for c in gap.here]
        assert keys == sorted(keys)
        keys2 = [(o.scenario_id, order[o.complement.kind], o.complement.ref) for o in gap.elsewhere]
        assert keys2 == sorted(keys2)


def field_names(value: Any) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in field_names(v)}
    if isinstance(value, list):
        return {k for v in value for k in field_names(v)}
    return set()


def test_the_plan_has_no_score_rank_best_or_compatibility_vocabulary() -> None:
    forbidden = FORBIDDEN_TOKENS | EXTRA_WORDS
    for plan in PLANS:
        names = field_names(plan.model_dump(mode="json"))
        assert [n for n in names if tokens(n) & forbidden] == []
    assert [n for n in ComplementPlan.model_fields if tokens(n) & forbidden] == []


def test_the_plan_never_says_a_complement_settles_the_judgement() -> None:
    assert "判定を変えません" in NOT_JUDGED_WARNING
    assert "承諾済みの支援だけ" in NOT_JUDGED_WARNING
    for plan in PLANS:
        assert NOT_JUDGED_WARNING in plan.warnings


@pytest.mark.parametrize("index", INDEXES)
def test_no_restricted_asset_appears_anywhere_in_a_plan(index: int) -> None:
    text = PLANS[index].model_dump_json()
    assert "asset-restricted-proposal" not in text
    assert "顧客X向け提案書" not in text


# ---- the API ----


def plan_url(run_id: str, scenario_id: str) -> str:
    return f"{BASE}/scenarios/{run_id}/capability-graph/complements?scenarioId={scenario_id}"


def test_with_the_flag_off_the_route_does_not_exist() -> None:
    for client in make_client(graph=False):
        run = new_run(client)
        sid = run["run"]["scenarios"][0]["scenarioId"]
        for who in ("pl", "member", "admin"):
            assert client.get(plan_url(run["runId"], sid), headers=role(who)).status_code == 404
        paths = client.get("/openapi.json").json()["paths"]
        assert "/api/v1/tste/scenarios/{run_id}/capability-graph/complements" not in paths


def test_with_the_flag_on_the_route_is_documented() -> None:
    for client in make_client(graph=True):
        paths = client.get("/openapi.json").json()["paths"]
        assert "/api/v1/tste/scenarios/{run_id}/capability-graph/complements" in paths


@pytest.mark.parametrize("who", ["pl", "staffing"])
def test_decision_makers_can_read_the_plan_and_it_matches_the_one_built_directly(who: str) -> None:
    for client in make_client(graph=True, v3=True):
        run = new_run(client)
        scenarios = [Scenario.model_validate(s) for s in run["run"]["scenarios"]]
        graphs = [graph_of(s, run["runId"]) for s in scenarios]
        assert len(graphs) > 1
        for graph in graphs:
            body = client.get(plan_url(run["runId"], graph.scenario_id), headers=role(who))
            assert body.status_code == 200
            direct = plan_complements(graph, graphs)
            assert body.json() == direct.model_dump(mode="json", by_alias=True)


@pytest.mark.parametrize("who", ["member", "tno_hr", "admin"])
def test_other_roles_are_refused_and_cannot_tell_whether_the_run_exists(who: str) -> None:
    for client in make_client(graph=True):
        run = new_run(client)
        sid = run["run"]["scenarios"][0]["scenarioId"]
        real = client.get(plan_url(run["runId"], sid), headers=role(who))
        missing = client.get(plan_url("run-does-not-exist", "S-NOPE"), headers=role(who))
        assert real.status_code == missing.status_code == 403

        def body(r: Any) -> dict[str, Any]:
            return {k: v for k, v in r.json()["error"].items() if k != "requestId"}

        assert body(real) == body(missing)


def test_reading_and_refusal_are_audited_without_content() -> None:
    for client in make_client(graph=True):
        run = new_run(client)
        sid = run["run"]["scenarios"][0]["scenarioId"]
        client.get(plan_url(run["runId"], sid), headers=role("pl"))
        client.get(plan_url(run["runId"], sid), headers=role("member"))
        events = client.get(f"{BASE}/audit?limit=50", headers=role("admin")).json()["events"]
        mine = [e for e in events if e.get("detail") == "capability_complements"]
        assert {(e["actorRole"], e["outcome"]) for e in mine} == {
            ("pl", "allowed"),
            ("member", "denied"),
        }
        assert all(e["action"] == "view_run" and e["runId"] == run["runId"] for e in mine)
        assert "complement" not in json.dumps([e for e in mine if "summary" in e])


def test_errors_for_a_missing_run_scenario_or_parameter() -> None:
    for client in make_client(graph=True):
        run = new_run(client)
        pl = role("pl")
        assert client.get(plan_url("run-nope", "S-1"), headers=pl).status_code == 404
        assert client.get(plan_url(run["runId"], "S-nope"), headers=pl).status_code == 404
        no_scenario = f"{BASE}/scenarios/{run['runId']}/capability-graph/complements"
        assert client.get(no_scenario, headers=pl).status_code == 422


def test_the_same_request_returns_the_same_body() -> None:
    for client in make_client(graph=True):
        run = new_run(client)
        sid = run["run"]["scenarios"][0]["scenarioId"]
        first = client.get(plan_url(run["runId"], sid), headers=role("pl"))
        second = client.get(plan_url(run["runId"], sid), headers=role("pl"))
        assert first.content == second.content


def test_the_response_carries_no_private_text_scoring_keys_or_restricted_asset() -> None:
    for client in make_client(graph=True, v3=True):
        run = new_run(client)
        for scenario in run["run"]["scenarios"]:
            response = client.get(
                plan_url(run["runId"], scenario["scenarioId"]), headers=role("pl")
            )
            assert response.status_code == 200
            assert "AI設計の経験を積みたい" not in response.text
            assert "asset-restricted-proposal" not in response.text
            assert "顧客X向け提案書" not in response.text
            forbidden = FORBIDDEN_TOKENS | EXTRA_WORDS
            assert [k for k in field_names(response.json()) if tokens(k) & forbidden] == []
