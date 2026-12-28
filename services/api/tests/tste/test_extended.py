"""ADR-013 slice 4: S4 Opportunity and S5 Resilience."""

import json
from typing import Any

from fastapi.testclient import TestClient

from app.tste.application.catalog import DISTRIBUTED_TEAM
from app.tste.domain.assemble import assemble
from app.tste.domain.extended import choose_backups, pick_extended
from app.tste.domain.generate import generate_scenarios
from app.tste.domain.metrics import compute_metrics
from app.tste.domain.proposal import Assignment, TeamProposal
from app.tste.domain.reason_codes import ReasonCode
from app.tste.domain.scenario import (
    Exclusion,
    Scenario,
    ScenarioPurpose,
    ScenarioRun,
    SearchConfig,
)
from app.tste.domain.search import Option, constrain_options, derive_options
from app.tste.fixtures.demo import AS_OF, build_five_person_demo
from tests.tste.test_decisions import BASE, decide, role
from tests.tste.test_realign import new_run, off_client, on_client

__all__ = ["off_client", "on_client"]

DEMO = build_five_person_demo()
S4, S5 = ScenarioPurpose.OPPORTUNITY, ScenarioPurpose.RESILIENCE


def run_with(
    *, extended: bool, config: SearchConfig | None = None, dataset: Any = DEMO
) -> ScenarioRun:
    return generate_scenarios(
        dataset, AS_OF, config, current_team=DISTRIBUTED_TEAM, realign=extended, extended=extended
    )


def find(run: ScenarioRun, purpose: ScenarioPurpose) -> Scenario:
    return next(s for s in run.scenarios if purpose in s.purposes)


def people(scenario: Scenario) -> set[tuple[str, str]]:
    return {(a.role_id, a.person_id) for a in scenario.proposal.assignments}


# ---- the switch ----


def test_nothing_changes_while_the_switch_is_off() -> None:
    run = run_with(extended=False)
    assert all(S4 not in s.purposes and S5 not in s.purposes for s in run.scenarios)
    assert all(u.purpose not in (S4, S5) for u in run.unavailable_purposes)
    assert all(s.opportunity is None and s.resilience is None for s in run.scenarios)
    assert all(s.proposal.backups == () for s in run.scenarios)


def test_switching_on_does_not_change_which_people_the_first_three_scenarios_use() -> None:
    off, on = run_with(extended=False), run_with(extended=True)
    first = {ScenarioPurpose.DELIVERY, ScenarioPurpose.BALANCED, ScenarioPurpose.GROWTH}
    for scenario in off.scenarios:
        mine = first & set(scenario.purposes)
        twin = next(s for s in on.scenarios if mine <= set(s.purposes))
        assert people(twin) == people(scenario)


# ---- S4 Opportunity ----


def test_s4_brings_in_help_from_outside_the_team() -> None:
    s4 = find(run_with(extended=True), S4)
    assert s4.opportunity is not None
    assert s4.opportunity.external_support_count + s4.opportunity.asset_reuse_count > 0
    assert s4.resilience is None or S5 in s4.purposes


def test_s4_is_the_candidate_with_the_most_outside_help() -> None:
    run = run_with(extended=True)
    s4 = find(run, S4)
    assert s4.opportunity is not None
    best = s4.opportunity.external_support_count + s4.opportunity.asset_reuse_count
    for other in run.scenarios:
        if other.opportunity is not None and other is not s4:
            assert (
                other.opportunity.external_support_count + other.opportunity.asset_reuse_count
                <= best
            )


def test_s4_never_counts_unanswered_support_as_confirmed() -> None:
    s4 = find(run_with(extended=True), S4)
    assert s4.metrics.support_hours_confirmed == 0


def test_without_any_outside_help_s4_says_why_instead_of_inventing_some() -> None:
    bare = DEMO.model_copy(
        update={
            "assets": (),
            "support_offers": tuple(
                o.model_copy(update={"revoked": True}) for o in DEMO.support_offers
            ),
        }
    )
    run = run_with(extended=True, dataset=bare)
    assert all(S4 not in s.purposes for s in run.scenarios)
    (missing,) = [u for u in run.unavailable_purposes if u.purpose is S4]
    assert missing.reason_code is ReasonCode.NETWORK_ACCESS_DENIED
    assert missing.safe_alternatives


# ---- S5 Resilience ----


def test_s5_names_a_stand_in_for_each_role_it_can() -> None:
    s5 = find(run_with(extended=True), S5)
    assert s5.resilience is not None and s5.proposal.backups
    main = {a.role_id: a.person_id for a in s5.proposal.assignments}
    assert {b.role_id for b in s5.proposal.backups} <= set(main)
    assert len({b.role_id for b in s5.proposal.backups}) == len(s5.proposal.backups)
    for backup in s5.proposal.backups:
        assert backup.person_id != main[backup.role_id]


def test_every_stand_in_meets_the_roles_necessary_conditions() -> None:
    s5 = find(run_with(extended=True), S5)
    options, _ = constrain_options(derive_options(DEMO, AS_OF), SearchConfig())
    for backup in s5.proposal.backups:
        assert backup.person_id in {o.person_id for o in options[backup.role_id]}


def test_stand_ins_are_spread_rather_than_piled_on_one_person() -> None:
    s5 = find(run_with(extended=True), S5)
    counts: dict[str, int] = {}
    for backup in s5.proposal.backups:
        counts[backup.person_id] = counts.get(backup.person_id, 0) + 1
    assert max(counts.values()) <= 2


def test_the_measures_follow_from_the_backups() -> None:
    s5 = find(run_with(extended=True), S5)
    assert s5.resilience is not None
    roles = {a.role_id for a in s5.proposal.assignments}
    covered = {b.role_id for b in s5.proposal.backups}
    assert s5.resilience.backup_coverage == len(covered & roles) / len(roles)
    critical = {r.role_id for r in DEMO.roles if r.is_critical}
    assert s5.resilience.single_points_of_failure == len((roles & critical) - covered)


def test_a_stand_in_is_a_proposal_that_needs_agreement() -> None:
    s5 = find(run_with(extended=True), S5)
    assert any("副担当の合意が未取得" in line for line in s5.explanation.uncertainties)
    other = next(s for s in run_with(extended=True).scenarios if S5 not in s.purposes)
    assert not any("副担当" in line for line in other.explanation.uncertainties)


def test_an_excluded_person_is_never_a_stand_in() -> None:
    config = SearchConfig(exclusions=(Exclusion(person_id="p-e"),))
    s5 = find(run_with(extended=True, config=config), S5)
    assert "p-e" not in {b.person_id for b in s5.proposal.backups}


def test_stand_ins_are_still_found_when_the_team_is_kept_as_it_is() -> None:
    run = run_with(extended=True, config=SearchConfig(keep_team_fixed=True))
    s5 = find(run, S5)
    assert s5.proposal.backups
    today = {(a.role_id, a.person_id) for a in DISTRIBUTED_TEAM.assignments}
    assert people(s5) == today


def test_s5_is_unavailable_when_nobody_else_can_cover() -> None:
    assembled = assemble(DEMO, DISTRIBUTED_TEAM, AS_OF)
    metrics = compute_metrics(
        assembled.dataset, assembled.proposal, (), assembled.evaluation, AS_OF
    )
    key = tuple(sorted((a.role_id, a.person_id) for a in DISTRIBUTED_TEAM.assignments))
    assert choose_backups(DISTRIBUTED_TEAM, {}) == ()
    picks = pick_extended([(key, (assembled, metrics))], DEMO, AS_OF, {})
    assert S5 not in {p for added in picks.purposes.values() for p in added}
    (missing,) = [u for u in picks.unavailable if u.purpose is S5]
    assert missing.reason_code is ReasonCode.INFEASIBLE_HARD_CONSTRAINT


def _candidate(team: TeamProposal, dataset: Any = DEMO) -> Any:
    assembled = assemble(dataset, team, AS_OF)
    metrics = compute_metrics(
        assembled.dataset, assembled.proposal, (), assembled.evaluation, AS_OF
    )
    key = tuple(sorted((a.role_id, a.person_id) for a in team.assignments))
    return key, (assembled, metrics)


def _option(role_id: str, person_id: str, *, pending: int = 0, stretch: bool = False) -> Option:
    return Option(
        role_id=role_id,
        person_id=person_id,
        is_stretch=stretch,
        pending_skills=pending,
        available_hours=10,
    )


def test_the_choice_of_s4_follows_the_amount_of_outside_help() -> None:
    one_asset = DEMO.model_copy(
        update={"assets": tuple(a for a in DEMO.assets if a.asset_id == "asset-km-template")}
    )
    rich, poor = _candidate(DISTRIBUTED_TEAM), _candidate(DISTRIBUTED_TEAM, one_asset)
    assert poor[1][0].dataset.assets and len(poor[1][0].dataset.assets) < len(DEMO.assets)
    # The poorer candidate sorts first, so order alone cannot explain the choice.
    poor_key = (("a-first", "p-x"),)
    picks = pick_extended([(poor_key, poor[1]), rich], DEMO, AS_OF, {})
    chosen = picks.opportunity[rich[0]]
    assert list(picks.opportunity) == [rich[0]]
    assert chosen.asset_reuse_count > 1


def test_the_choice_of_s5_prefers_fewer_single_points_of_failure() -> None:
    wide = _candidate(DISTRIBUTED_TEAM)
    narrow_team = TeamProposal(assignments=(Assignment(role_id="role-qa", person_id="p-d"),))
    narrow = _candidate(narrow_team)
    options = {
        "role-customer": [_option("role-customer", "p-a")],
        "role-qa": [_option("role-qa", "p-c")],
    }
    picks = pick_extended([wide, narrow], DEMO, AS_OF, options)
    assert list(picks.resilience) == [narrow[0]]
    assert picks.resilience[narrow[0]].backup_coverage == 1.0


def test_a_team_with_no_stand_in_at_all_is_not_chosen_for_s5() -> None:
    wide = _candidate(DISTRIBUTED_TEAM)
    picks = pick_extended([wide], DEMO, AS_OF, {"role-unknown": [_option("role-unknown", "p-a")]})
    assert not picks.resilience and not picks.backups


def test_stand_ins_prefer_confirmed_evidence_and_never_the_person_in_the_role() -> None:
    team = TeamProposal(assignments=(Assignment(role_id="role-qa", person_id="p-d"),))
    options = {
        "role-qa": [
            _option("role-qa", "p-d"),
            _option("role-qa", "p-b", pending=2),
            _option("role-qa", "p-c", pending=0),
            _option("role-qa", "p-e", stretch=True),
        ]
    }
    assert [(b.role_id, b.person_id) for b in choose_backups(team, options)] == [("role-qa", "p-c")]


def test_one_person_is_not_asked_to_stand_in_for_everything() -> None:
    team = TeamProposal(
        assignments=(
            Assignment(role_id="role-a", person_id="p-1"),
            Assignment(role_id="role-b", person_id="p-2"),
            Assignment(role_id="role-c", person_id="p-3"),
        )
    )
    options = {r: [_option(r, "p-x"), _option(r, "p-y")] for r in ("role-a", "role-b", "role-c")}
    chosen = [b.person_id for b in choose_backups(team, options)]
    assert sorted(chosen) == ["p-x", "p-x", "p-y"] or sorted(chosen) == ["p-x", "p-y", "p-y"]
    assert max(chosen.count("p-x"), chosen.count("p-y")) == 2


def test_s4_and_s5_are_reproducible() -> None:
    assert run_with(extended=True).without_timing() == run_with(extended=True).without_timing()


# ---- the API ----


def test_the_api_without_the_switch_has_neither(off_client: TestClient) -> None:
    body = new_run(off_client)
    purposes = {p for s in body["run"]["scenarios"] for p in s["purposes"]}
    assert not purposes & {"opportunity", "resilience"}
    assert all(
        s["opportunity"] is None and s["resilience"] is None for s in body["run"]["scenarios"]
    )


def test_the_api_with_the_switch_returns_both(on_client: TestClient) -> None:
    body = new_run(on_client)
    scenarios = body["run"]["scenarios"]
    s4 = next(s for s in scenarios if "opportunity" in s["purposes"])
    s5 = next(s for s in scenarios if "resilience" in s["purposes"])
    assert s4["opportunity"]["externalSupportCount"] + s4["opportunity"]["assetReuseCount"] > 0
    assert s5["proposal"]["backups"] and set(s5["resilience"]) == {
        "singlePointsOfFailure",
        "backupCoverage",
        "maxRolesPerPerson",
    }


def test_recommending_s5_asks_only_the_people_on_the_team(on_client: TestClient) -> None:
    body = new_run(on_client)
    s5 = next(s for s in body["run"]["scenarios"] if "resilience" in s["purposes"])
    response = decide(
        on_client, body["runId"], {"kind": "recommend", "scenarioId": s5["scenarioId"]}
    )
    assert response.status_code == 201
    decision = response.json()["decision"]
    on_team = {a["personId"] for a in s5["proposal"]["assignments"]}
    assert {a["personId"] for a in decision["finalAssignments"]} == on_team


def test_the_new_scenarios_carry_no_scores_or_rankings(on_client: TestClient) -> None:
    from tests.tste.test_schema_forbidden_fields import FORBIDDEN_TOKENS, tokens

    body = new_run(on_client)

    def keys(value: Any) -> set[str]:
        if isinstance(value, dict):
            return set(value) | {k for v in value.values() for k in keys(v)}
        if isinstance(value, list):
            return {k for v in value for k in keys(v)}
        return set()

    assert not [k for k in keys(body["run"]) if tokens(k) & FORBIDDEN_TOKENS]


def test_the_diff_reports_the_new_scenarios(on_client: TestClient) -> None:
    body = new_run(on_client)
    result = on_client.post(
        f"{BASE}/scenarios/{body['runId']}/recompute",
        json={"events": [{"eventType": "member_unavailable", "personId": "p-e"}]},
        headers=role("pl"),
    )
    assert result.status_code == 201
    purposes = {c["purpose"] for c in result.json()["diff"]["purposes"]}
    assert {"opportunity", "resilience"} <= purposes
    assert json.dumps(result.json())


# ---- ADR-025: S4 and S5 are not limited to the S1-S3 front ----


def test_s4_may_come_from_outside_the_first_three_front_and_says_so() -> None:
    before = {frozenset(people(s)) for s in run_with(extended=False).scenarios if s.purposes}
    run = run_with(extended=True)
    s4 = find(run, S4)
    assert s4.opportunity is not None
    note = [t for t in s4.explanation.tradeoffs if "S1〜S3 を比べた候補の外" in t]
    assert note
    assert frozenset(people(s4)) not in before
    for purpose in (ScenarioPurpose.DELIVERY, ScenarioPurpose.BALANCED):
        assert not [t for t in find(run, purpose).explanation.tradeoffs if "S1〜S3" in t]


def test_s4_counts_at_least_as_much_outside_help_as_any_front_candidate() -> None:
    run = run_with(extended=True)
    s4 = find(run, S4)
    assert s4.opportunity is not None
    chosen = s4.opportunity.external_support_count + s4.opportunity.asset_reuse_count
    old = pick_extended(
        [
            (
                tuple(sorted((a.role_id, a.person_id) for a in s.proposal.assignments)),
                (assemble(DEMO, s.proposal, AS_OF), s.metrics),
            )
            for s in run_with(extended=False).scenarios
        ],
        DEMO,
        AS_OF,
        {},
    )
    for metrics in old.opportunity.values():
        assert chosen >= metrics.external_support_count + metrics.asset_reuse_count


def test_the_wider_search_is_counted_in_the_run_metadata() -> None:
    off = generate_scenarios(DEMO, AS_OF)
    on = generate_scenarios(DEMO, AS_OF, extended=True)
    assert on.metadata.nodes_examined > off.metadata.nodes_examined
    assert on.metadata.candidate_teams_examined >= off.metadata.candidate_teams_examined
    assert on.metadata.search_version == "tste-search-2"


def test_the_same_inputs_give_the_same_s4_and_s5() -> None:
    first, second = run_with(extended=True), run_with(extended=True)
    assert first.model_dump(exclude={"metadata"}) == second.model_dump(exclude={"metadata"})


def test_a_stand_in_needs_the_hours_on_top_of_what_they_already_do() -> None:
    """v10 AT-R09: two people at 40h each, each the other's possible stand-in. Neither can take
    over the other's 40h, so no stand-in is named and no cover is claimed."""
    base = {r.role_id: r for r in DEMO.roles}
    roles = {
        rid: base[rid].model_copy(update={"capacity_hours_per_week": 40.0})
        for rid in ("role-customer", "role-qa")
    }
    team = TeamProposal(
        assignments=(
            Assignment(role_id="role-customer", person_id="p-x"),
            Assignment(role_id="role-qa", person_id="p-y"),
        )
    )
    options = {
        "role-customer": [Option("role-customer", "p-y", False, 0, 40.0)],
        "role-qa": [Option("role-qa", "p-x", False, 0, 40.0)],
    }
    assert len(choose_backups(team, options)) == 2  # a name on paper, without the hours check
    assert choose_backups(team, options, roles) == ()
    roomy = {
        "role-customer": [Option("role-customer", "p-y", False, 0, 80.0)],
        "role-qa": [Option("role-qa", "p-x", False, 0, 80.0)],
    }
    assert len(choose_backups(team, roomy, roles)) == 2
