import time
from collections.abc import Callable
from datetime import date

from app.tste.domain.constraints import evaluate
from app.tste.domain.dataset import TsteDataset
from app.tste.domain.enums import AcceptanceStatus
from app.tste.domain.generate import generate_scenarios
from app.tste.domain.operating import improve_work_context
from app.tste.domain.pareto import dominates, pareto_front
from app.tste.domain.proposal import Assignment, TeamProposal
from app.tste.domain.reason_codes import ReasonCode
from app.tste.domain.scenario import (
    ObjectiveMetrics,
    Scenario,
    ScenarioPurpose,
    ScenarioRun,
    SearchConfig,
)
from app.tste.domain.search import SearchOutcome, SearchProblem
from app.tste.fixtures.demo import AS_OF, build_five_person_demo
from app.tste.fixtures.extended import build_extended_demo
from tests.tste.test_schema_forbidden_fields import FORBIDDEN_TOKENS, tokens

DEMO = build_five_person_demo()


def replace(dataset: TsteDataset, **fields: object) -> TsteDataset:
    return TsteDataset(**{**dataset.__dict__, **fields})


def stepping_clock(step: float) -> Callable[[], float]:
    now = {"t": 0.0}

    def clock() -> float:
        now["t"] += step
        return now["t"]

    return clock


def composition(scenario: Scenario) -> tuple[tuple[str, str], ...]:
    return tuple(sorted((a.role_id, a.person_id) for a in scenario.proposal.assignments))


def metrics(**overrides: object) -> ObjectiveMetrics:
    base: dict[str, object] = {
        "critical_role_coverage": 1.0,
        "verified_skill_coverage": 1.0,
        "unconfirmed_items": 0,
        "peak_utilization": 0.5,
        "multi_role_people": 0,
        "stretch_roles": 0,
        "disclosed_stretch_wishes": 0,
        "support_hours_confirmed": 0.0,
        "support_hours_pending": 0.0,
        "cross_location_dependencies": 0,
        "distinct_locations": 1,
        "min_core_overlap_hours": None,
    }
    return ObjectiveMetrics(**{**base, **overrides})  # type: ignore[arg-type]


def test_demo_produces_scenarios_or_reasons() -> None:
    """AT-01."""
    run = generate_scenarios(DEMO, AS_OF)
    assert run.scenarios and run.failure is None


def test_every_scenario_is_hard_constraint_clean_and_needs_a_human() -> None:
    run = generate_scenarios(DEMO, AS_OF)
    for scenario in run.scenarios:
        assert not scenario.evaluation.failures
        assert scenario.human_decision_required
        assert scenario.evaluation == evaluate(
            DEMO.model_copy(
                update={"support_requests": (*DEMO.support_requests, *scenario.support_plan)}
            ),
            scenario.proposal,
            AS_OF,
        )


def test_three_purposes_are_each_covered_or_explained() -> None:
    """AT-02: each purpose is delivered by a scenario or comes with a reason and alternatives."""
    run = generate_scenarios(DEMO, AS_OF)
    covered = {p for s in run.scenarios for p in s.purposes}
    explained = {u.purpose for u in run.unavailable_purposes}
    assert covered | explained == {
        ScenarioPurpose.DELIVERY,
        ScenarioPurpose.BALANCED,
        ScenarioPurpose.GROWTH,
    }
    assert not covered & explained
    assert all(u.safe_alternatives for u in run.unavailable_purposes)


def test_scenarios_never_repeat_a_team_under_another_name() -> None:
    """FR-034: identical teams are merged into one scenario carrying several purposes."""
    for dataset in (DEMO, build_extended_demo()):
        run = generate_scenarios(dataset, AS_OF)
        compositions = [composition(s) for s in run.scenarios]
        assert len(compositions) == len(set(compositions))
        assert len({s.scenario_id for s in run.scenarios}) == len(run.scenarios)


def test_growth_scenario_pairs_stretch_with_unaccepted_support() -> None:
    run = generate_scenarios(DEMO, AS_OF)
    growth = next(s for s in run.scenarios if ScenarioPurpose.GROWTH in s.purposes)
    assert growth.metrics.stretch_roles >= 1
    assert growth.support_plan
    assert all(r.acceptance_status is AcceptanceStatus.PENDING for r in growth.support_plan)
    assert growth.metrics.support_hours_pending > 0
    assert growth.metrics.support_hours_confirmed == 0
    assert not growth.evaluation.is_executable
    assert any("承諾が未取得" in u for u in growth.explanation.uncertainties)


def test_growth_needs_a_disclosed_wish_but_neutral_scenarios_still_exist() -> None:
    """AT-07: no disclosed wish means no Growth scenario, never a penalty elsewhere."""
    no_wishes = replace(DEMO, preferences=())
    run = generate_scenarios(no_wishes, AS_OF)
    assert run.scenarios
    growth = next(u for u in run.unavailable_purposes if u.purpose is ScenarioPurpose.GROWTH)
    assert growth.reason_code is ReasonCode.NO_CONSENTED_PREFERENCE
    assert all(ScenarioPurpose.GROWTH not in s.purposes for s in run.scenarios)


def test_undisclosed_preference_content_does_not_change_results() -> None:
    changed = tuple(
        p.model_copy(update={"career_goals": ("まったく別の内容",)}) if p.person_id == "p-d" else p
        for p in DEMO.preferences
    )
    base = generate_scenarios(DEMO, AS_OF)
    other = generate_scenarios(replace(DEMO, preferences=changed), AS_OF)
    assert base.scenarios == other.scenarios


def test_names_and_titles_are_not_inputs_to_the_result() -> None:
    """AT-09 (structural): only job-related evidence, capacity and consent drive the result."""
    relabeled = tuple(
        p.model_copy(
            update={"pseudonym": f"別名{i}", "current_role": "別の役職", "grade_ref": "G-x"}
        )
        for i, p in enumerate(DEMO.persons)
    )
    base = generate_scenarios(DEMO, AS_OF)
    other = generate_scenarios(replace(DEMO, persons=relabeled), AS_OF)
    assert [s.scenario_id for s in base.scenarios] == [s.scenario_id for s in other.scenarios]
    assert [s.proposal for s in base.scenarios] == [s.proposal for s in other.scenarios]


def collect_keys(value: object) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in collect_keys(v)}
    if isinstance(value, list):
        return {k for v in value for k in collect_keys(v)}
    return set()


def test_output_has_no_person_score_ranking_or_relationship_fields() -> None:
    """HC-T1 / HC-T2 on the actual serialized output."""
    keys = collect_keys(generate_scenarios(DEMO, AS_OF).model_dump(mode="json"))
    assert {k for k in keys if tokens(k) & FORBIDDEN_TOKENS} == set()


def test_each_scenario_is_fully_explained() -> None:
    """NFR-06."""
    run = generate_scenarios(DEMO, AS_OF)
    assert len(run.scenarios) >= 2
    for scenario in run.scenarios:
        e = scenario.explanation
        assert e.why_selected and e.benefits and e.tradeoffs and e.uncertainties
        assert e.evidence_refs
        assert e.differences_from_other_scenarios
        assert e.data_as_of == AS_OF


def test_reproducible_for_same_snapshot_and_seed() -> None:
    """AT-13."""
    first = generate_scenarios(DEMO, AS_OF, SearchConfig(seed=7))
    second = generate_scenarios(DEMO, AS_OF, SearchConfig(seed=7))
    assert first.without_timing() == second.without_timing()
    assert first.metadata.snapshot_hash == second.metadata.snapshot_hash


def test_snapshot_changes_when_inputs_or_seed_change() -> None:
    base = generate_scenarios(DEMO, AS_OF).metadata.snapshot_hash
    assert generate_scenarios(DEMO, AS_OF, SearchConfig(seed=1)).metadata.snapshot_hash != base
    assert generate_scenarios(DEMO, date(2026, 11, 10)).metadata.snapshot_hash != base
    changed = replace(DEMO, capacity=DEMO.capacity[:-1])
    assert generate_scenarios(changed, AS_OF).metadata.snapshot_hash != base


def test_time_limit_is_excluded_from_snapshot() -> None:
    a = generate_scenarios(DEMO, AS_OF, SearchConfig(time_limit_seconds=5)).metadata
    b = generate_scenarios(DEMO, AS_OF, SearchConfig(time_limit_seconds=50)).metadata
    assert a.snapshot_hash == b.snapshot_hash


def test_timeout_without_any_team_reports_solver_timeout() -> None:
    """AT-12."""
    run = generate_scenarios(
        DEMO, AS_OF, SearchConfig(time_limit_seconds=1), clock=stepping_clock(5)
    )
    assert run.metadata.timed_out
    assert not run.metadata.exhausted
    assert run.scenarios == ()
    assert run.failure is not None
    assert run.failure.reason_code is ReasonCode.SOLVER_TIMEOUT


def test_timeout_with_partial_results_marks_them_provisional() -> None:
    """AT-12: an interrupted search never claims optimality."""
    run = generate_scenarios(
        DEMO, AS_OF, SearchConfig(time_limit_seconds=30), clock=stepping_clock(1)
    )
    assert run.metadata.timed_out
    assert not run.metadata.exhausted
    assert run.scenarios, "this clock budget is expected to allow at least one team"
    for scenario in run.scenarios:
        assert scenario.provisional
        assert any("暫定案" in u for u in scenario.explanation.uncertainties)


def test_complete_run_is_not_marked_provisional_but_never_claims_optimality() -> None:
    run = generate_scenarios(DEMO, AS_OF)
    assert not run.metadata.timed_out
    assert all(not s.provisional for s in run.scenarios)
    assert all(any("最適" in u for u in s.explanation.uncertainties) for s in run.scenarios)


def test_role_with_no_possible_candidate_explains_why() -> None:
    """FR-041: generation says which role is blocked and what to do."""
    impossible = DEMO.roles[1].model_copy(update={"capacity_hours_per_week": 50})
    dataset = replace(DEMO, roles=(DEMO.roles[0], impossible, *DEMO.roles[2:]))
    run = generate_scenarios(dataset, AS_OF)
    assert run.scenarios == ()
    assert run.failure is not None
    assert run.failure.reason_code is ReasonCode.INFEASIBLE_HARD_CONSTRAINT
    assert run.failure.blocking_role_ids == ("role-ai-design",)
    assert run.failure.safe_alternatives


def test_distributed_team_gets_collaboration_only_improvements() -> None:
    """AT-06: Osaka x3, Nagoya x1, Tokyo x1 — improve working agreements, keep the members."""
    team = TeamProposal(
        assignments=(
            Assignment(role_id="role-customer", person_id="p-e"),
            Assignment(role_id="role-ai-design", person_id="p-a"),
            Assignment(role_id="role-requirements", person_id="p-b"),
            Assignment(role_id="role-qa", person_id="p-d"),
            Assignment(role_id="role-knowledge", person_id="p-c"),
        )
    )
    improvement = improve_work_context(DEMO, team, AS_OF)
    assert improvement.base_assignments == team.assignments
    assert improvement.friction.distinct_locations == 3
    topics = {a.topic for a in improvement.actions}
    assert {"同期時間", "決定の記録", "依存関係"} <= topics
    run = generate_scenarios(DEMO, AS_OF, current_team=team)
    assert run.operating_improvement == improvement


def test_single_location_team_needs_no_cross_site_actions() -> None:
    team = TeamProposal(
        assignments=(
            Assignment(role_id="role-ai-design", person_id="p-a"),
            Assignment(role_id="role-requirements", person_id="p-b"),
        )
    )
    topics = {a.topic for a in improve_work_context(DEMO, team, AS_OF).actions}
    assert "同期時間" not in topics


class FixedSearch:
    """A stand-in strategy that proposes exactly the given teams (role -> person)."""

    def __init__(self, *teams: dict[str, str]) -> None:
        self.teams = teams or (GOOD_TEAM,)

    def search(
        self, problem: SearchProblem, config: SearchConfig, clock: Callable[[], float]
    ) -> SearchOutcome:
        built = [
            tuple(
                next(o for o in problem.options[role] if o.person_id == person and not o.is_stretch)
                for role, person in pick.items()
            )
            for pick in self.teams
        ]
        return SearchOutcome(built, 1, True, False)


GOOD_TEAM = {
    "role-customer": "p-c",
    "role-ai-design": "p-a",
    "role-requirements": "p-b",
    "role-qa": "p-d",
}


def test_search_strategy_is_replaceable() -> None:
    """ADR-012: the solver sits behind an interface so it can be swapped later."""
    run = generate_scenarios(DEMO, AS_OF, search=FixedSearch())
    assert run.metadata.exhausted
    assert {p for s in run.scenarios for p in s.purposes} >= {ScenarioPurpose.DELIVERY}
    assert {a.person_id for s in run.scenarios for a in s.proposal.assignments} == {
        "p-a",
        "p-b",
        "p-c",
        "p-d",
    }


def test_teams_violating_hard_constraints_are_discarded_even_if_search_returns_them() -> None:
    """Defence in depth: pruning is only a heuristic; the full evaluation has the last word."""
    missing_critical_role = {k: v for k, v in GOOD_TEAM.items() if k != "role-qa"}
    run = generate_scenarios(DEMO, AS_OF, search=FixedSearch(GOOD_TEAM, missing_critical_role))
    assert run.metadata.candidate_teams_examined == 1
    assert all(len(s.proposal.assignments) == 4 for s in run.scenarios)
    assert all(not s.evaluation.unfilled_critical_role_ids for s in run.scenarios)


def test_search_returning_only_invalid_teams_yields_a_reasoned_failure() -> None:
    missing_critical_role = {k: v for k, v in GOOD_TEAM.items() if k != "role-qa"}
    run = generate_scenarios(DEMO, AS_OF, search=FixedSearch(missing_critical_role))
    assert run.scenarios == ()
    assert run.failure is not None
    assert run.failure.reason_code is ReasonCode.INFEASIBLE_HARD_CONSTRAINT


def test_dominance_and_front() -> None:
    better = metrics(verified_skill_coverage=1.0, peak_utilization=0.4)
    worse = metrics(verified_skill_coverage=0.8, peak_utilization=0.6)
    assert dominates(better, worse)
    assert not dominates(worse, better)
    assert not dominates(better, better)
    items = [better, worse]
    front = pareto_front(items, lambda m: m)
    assert worse not in front
    assert better in front


def test_pareto_keeps_genuine_tradeoffs() -> None:
    a = metrics(verified_skill_coverage=1.0, peak_utilization=0.9)
    b = metrics(verified_skill_coverage=0.8, peak_utilization=0.3)
    front = pareto_front([a, b], lambda m: m)
    assert len(front) == 2


def test_pov_scale_generation_is_within_ten_seconds() -> None:
    """NFR-04: ~20 people, 3 projects, ~20 roles."""
    base = build_extended_demo()
    extra_people = tuple(
        p.model_copy(update={"person_id": f"{p.person_id}-x", "pseudonym": f"{p.pseudonym}x"})
        for p in base.persons[:5]
    )
    extra_evidence = tuple(
        e.model_copy(update={"evidence_id": f"{e.evidence_id}-x", "person_id": f"{e.person_id}-x"})
        for e in base.evidence
        if e.person_id in {p.person_id for p in base.persons[:5]}
    )
    extra_capacity = tuple(
        c.model_copy(update={"capacity_id": f"{c.capacity_id}-x", "person_id": f"{c.person_id}-x"})
        for c in base.capacity
        if c.person_id in {p.person_id for p in base.persons[:5]}
    )
    extra_roles = tuple(r.model_copy(update={"role_id": f"{r.role_id}-x"}) for r in base.roles[:8])
    big = replace(
        base,
        persons=(*base.persons, *extra_people),
        evidence=(*base.evidence, *extra_evidence),
        capacity=(*base.capacity, *extra_capacity),
        roles=(*base.roles, *extra_roles),
    )
    assert len(big.persons) == 20
    assert len(big.roles) == 20
    started = time.perf_counter()
    run: ScenarioRun = generate_scenarios(big, AS_OF)
    elapsed = time.perf_counter() - started
    assert elapsed < 10
    assert run.scenarios or run.failure
