"""ADR-015 Slice 3 (CG-07): what changes between two capability graph projections."""

from itertools import permutations
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.tste.application.catalog import DISTRIBUTED_TEAM
from app.tste.domain.assets import AssetAvailability
from app.tste.domain.capability_diff import (
    ChangeKind,
    ProjectionDiff,
    diff_projections,
)
from app.tste.domain.capability_graph import GraphProjection, build_projection
from app.tste.domain.enums import AcceptanceStatus, EvidenceLevel
from app.tste.domain.evaluation import ConstraintStatus, SkillCoverageStatus
from app.tste.domain.generate import generate_scenarios
from app.tste.fixtures.demo import AS_OF, build_five_person_demo
from tests.tste.test_capability_graph import make_client, new_run
from tests.tste.test_decisions import BASE, role
from tests.tste.test_schema_forbidden_fields import FORBIDDEN_TOKENS, tokens

DEMO = build_five_person_demo()
RUN = generate_scenarios(DEMO, AS_OF, current_team=DISTRIBUTED_TEAM, realign=True, extended=True)


def graph(index: int) -> GraphProjection:
    return build_projection(
        dataset=DEMO,
        scenario=RUN.scenarios[index],
        as_of=AS_OF,
        run_id="run-test",
        snapshot_hash=RUN.metadata.snapshot_hash,
        rules_version=RUN.metadata.rules_version,
    )


def index_of(purpose: str) -> int:
    return next(i for i, s in enumerate(RUN.scenarios) if purpose in [p.value for p in s.purposes])


GRAPHS = [graph(i) for i in range(len(RUN.scenarios))]
PAIRS = list(permutations(range(len(GRAPHS)), 2))


def test_the_same_scenario_has_no_changes() -> None:
    for g in GRAPHS:
        diff = diff_projections(g, g)
        assert diff.roles == () and diff.unchanged_roles == len(g.roles)
        assert all(c.before == c.after for c in diff.skill_status_counts)
        assert diff.pending_support_before == diff.pending_support_after
        assert diff.interventions_before == diff.interventions_after


@pytest.mark.parametrize(("a", "b"), PAIRS)
def test_reversing_the_comparison_reverses_every_change(a: int, b: int) -> None:
    forward = diff_projections(GRAPHS[a], GRAPHS[b])
    backward = diff_projections(GRAPHS[b], GRAPHS[a])
    assert {r.role_id for r in forward.roles} == {r.role_id for r in backward.roles}
    reverse = {r.role_id: r for r in backward.roles}
    for change in forward.roles:
        other = reverse[change.role_id]
        assert (change.assignee_before, change.assignee_after) == (
            other.assignee_after,
            other.assignee_before,
        )
        assert (change.constraint_before, change.constraint_after) == (
            other.constraint_after,
            other.constraint_before,
        )
        assert {(s.skill_id, s.coverage_before, s.coverage_after) for s in change.skills} == {
            (s.skill_id, s.coverage_after, s.coverage_before) for s in other.skills
        }
    assert forward.pending_support_before == backward.pending_support_after
    assert forward.interventions_before == backward.interventions_after


@pytest.mark.parametrize(("a", "b"), PAIRS)
def test_nothing_is_missed_and_nothing_is_invented(a: int, b: int) -> None:
    before, after = GRAPHS[a], GRAPHS[b]
    diff = diff_projections(before, after)
    old = {r.role_id: r for r in before.roles}
    new = {r.role_id: r for r in after.roles}
    changed = {r.role_id: r for r in diff.roles}
    assert len(changed) + diff.unchanged_roles == len(new)
    for role_id, view in new.items():
        was = old[role_id]
        same = (
            was.assignee_label == view.assignee_label
            and was.constraint_status is view.constraint_status
            and [(s.skill_id, s.coverage, s.verified_level) for s in was.skills]
            == [(s.skill_id, s.coverage, s.verified_level) for s in view.skills]
            and {(s.offer_id, s.status) for s in was.support}
            == {(s.offer_id, s.status) for s in view.support}
            and {(x.asset_id, x.availability) for x in was.assets}
            == {(x.asset_id, x.availability) for x in view.assets}
            and {x.person_id for x in was.backups} == {x.person_id for x in view.backups}
        )
        assert (role_id not in changed) is same, role_id
    for change in diff.roles:
        for skill in change.skills:
            was_skill = next(s for s in old[change.role_id].skills if s.skill_id == skill.skill_id)
            now_skill = next(s for s in new[change.role_id].skills if s.skill_id == skill.skill_id)
            assert (skill.coverage_before, skill.coverage_after) == (
                was_skill.coverage,
                now_skill.coverage,
            )


@pytest.mark.parametrize(("a", "b"), PAIRS)
def test_the_totals_add_up(a: int, b: int) -> None:
    before, after = GRAPHS[a], GRAPHS[b]
    diff = diff_projections(before, after)
    assert sum(c.before for c in diff.skill_status_counts) == sum(
        len(r.skills) for r in before.roles
    )
    assert sum(c.after for c in diff.skill_status_counts) == sum(len(r.skills) for r in after.roles)
    assert diff.pending_support_before == sum(
        1 for r in before.roles for s in r.support if s.status.value == "pending"
    )
    assert diff.interventions_after == len(after.interventions)
    assert (diff.feasibility_before, diff.feasibility_after) == (
        before.feasibility,
        after.feasibility,
    )


def test_a_different_person_in_a_role_is_reported_with_both_names() -> None:
    first, second = GRAPHS[index_of("delivery")], GRAPHS[index_of("balanced")]
    diff = diff_projections(first, second)
    moved = [r for r in diff.roles if r.assignee_before != r.assignee_after]
    assert moved
    for change in moved:
        assert change.assignee_before and change.assignee_after


def test_support_that_disappears_is_reported_as_removed() -> None:
    with_support = GRAPHS[index_of("delivery")]
    without = GRAPHS[index_of("balanced")]
    assert any(r.support for r in with_support.roles) and not any(r.support for r in without.roles)
    diff = diff_projections(with_support, without)
    kinds = {s.change for r in diff.roles for s in r.support}
    assert kinds == {ChangeKind.REMOVED}
    assert diff.pending_support_before > diff.pending_support_after == 0


def test_assets_and_changes_to_how_the_team_works_appear_only_where_they_are() -> None:
    plain, realign = GRAPHS[index_of("balanced")], GRAPHS[index_of("realign")]
    diff = diff_projections(plain, realign)
    added = {a.name for r in diff.roles for a in r.assets if a.change is ChangeKind.ADDED}
    assert added == {a.name for r in realign.roles for a in r.assets}
    assert diff.interventions_before == 0 < diff.interventions_after


def test_stand_ins_added_are_reported_per_person() -> None:
    plain, resilient = GRAPHS[index_of("balanced")], GRAPHS[index_of("resilience")]
    diff = diff_projections(plain, resilient)
    reported = {(r.role_id, b.person_id) for r in diff.roles for b in r.backups}
    assert reported == {(r.role_id, b.person_id) for r in resilient.roles for b in r.backups}
    assert {b.change for r in diff.roles for b in r.backups} == {ChangeKind.ADDED}


def test_a_restricted_asset_never_appears_in_any_comparison() -> None:
    for a, b in PAIRS:
        text = diff_projections(GRAPHS[a], GRAPHS[b]).model_dump_json()
        assert "asset-restricted-proposal" not in text and "顧客X向け提案書" not in text


def test_a_difference_carries_no_verdict_score_or_rank() -> None:
    names: list[str] = []

    def collect(model: type) -> None:
        for name, info in model.model_fields.items():  # type: ignore[attr-defined]
            names.append(name)
            args = getattr(info.annotation, "__args__", ())
            for arg in (info.annotation, *args):
                if isinstance(arg, type) and hasattr(arg, "model_fields"):
                    collect(arg)

    collect(ProjectionDiff)
    assert [n for n in names if tokens(n) & FORBIDDEN_TOKENS] == []
    assert not {"better", "worse", "winner", "delta", "verdict"} & set(names)


# ---- one difference at a time ----

BASE_GRAPH = GRAPHS[index_of("delivery")]
ROLE_ID = "role-ai-design"
BASE_ROLE = next(r for r in BASE_GRAPH.roles if r.role_id == ROLE_ID)


def with_role(graph: GraphProjection, role_id: str, **changes: Any) -> GraphProjection:
    roles = tuple(r.model_copy(update=changes) if r.role_id == role_id else r for r in graph.roles)
    return graph.model_copy(update={"roles": roles})


def only_role_change(changed: GraphProjection, base: GraphProjection = BASE_GRAPH) -> Any:
    diff = diff_projections(base, changed)
    assert [r.role_id for r in diff.roles] == [ROLE_ID]
    assert diff.unchanged_roles == len(base.roles) - 1
    return diff.roles[0]


def test_a_new_assignee_alone_is_reported() -> None:
    change = only_role_change(with_role(BASE_GRAPH, ROLE_ID, assignee_label="Zさん（架空）"))
    assert (change.assignee_before, change.assignee_after) == (
        BASE_ROLE.assignee_label,
        "Zさん（架空）",
    )
    assert change.skills == () and change.support == ()


def test_a_new_judgement_of_the_role_alone_is_reported() -> None:
    new = (
        ConstraintStatus.PASSED
        if BASE_ROLE.constraint_status is not ConstraintStatus.PASSED
        else ConstraintStatus.FAILED
    )
    change = only_role_change(with_role(BASE_GRAPH, ROLE_ID, constraint_status=new))
    assert (change.constraint_before, change.constraint_after) == (BASE_ROLE.constraint_status, new)


def test_a_new_coverage_of_one_skill_alone_is_reported_with_exact_totals() -> None:
    first = BASE_ROLE.skills[0]
    new = (
        SkillCoverageStatus.UNCONFIRMED
        if first.coverage is not SkillCoverageStatus.UNCONFIRMED
        else SkillCoverageStatus.MET
    )
    changed = with_role(
        BASE_GRAPH,
        ROLE_ID,
        skills=(first.model_copy(update={"coverage": new}), *BASE_ROLE.skills[1:]),
    )
    diff = diff_projections(BASE_GRAPH, changed)
    (change,) = only_role_change(changed).skills
    assert (change.coverage_before, change.coverage_after) == (first.coverage, new)
    counts = {c.coverage: (c.before, c.after) for c in diff.skill_status_counts}
    total_before = _count(BASE_GRAPH, first.coverage)
    assert counts[first.coverage] == (total_before, total_before - 1)
    assert counts[new] == (_count(BASE_GRAPH, new), _count(BASE_GRAPH, new) + 1)


def _count(graph: GraphProjection, status: SkillCoverageStatus) -> int:
    return sum(1 for r in graph.roles for s in r.skills if s.coverage is status)


def test_a_new_verified_level_alone_is_reported() -> None:
    first = BASE_ROLE.skills[0]
    new = EvidenceLevel.L5 if first.verified_level is not EvidenceLevel.L5 else EvidenceLevel.L4
    changed = with_role(
        BASE_GRAPH,
        ROLE_ID,
        skills=(first.model_copy(update={"verified_level": new}), *BASE_ROLE.skills[1:]),
    )
    (change,) = only_role_change(changed).skills
    assert (change.verified_level_before, change.verified_level_after) == (
        first.verified_level,
        new,
    )
    assert change.coverage_before is change.coverage_after


def test_a_support_request_answered_is_reported_as_changed() -> None:
    support = BASE_ROLE.support[0]
    assert support.status is AcceptanceStatus.PENDING
    changed = with_role(
        BASE_GRAPH,
        ROLE_ID,
        support=(support.model_copy(update={"status": AcceptanceStatus.ACCEPTED}),),
    )
    diff = diff_projections(BASE_GRAPH, changed)
    (change,) = only_role_change(changed).support
    assert (change.change, change.status_before, change.status_after) == (
        ChangeKind.CHANGED,
        AcceptanceStatus.PENDING,
        AcceptanceStatus.ACCEPTED,
    )
    assert (diff.pending_support_before, diff.pending_support_after) == (
        _pending(BASE_GRAPH),
        _pending(BASE_GRAPH) - 1,
    )


def _pending(graph: GraphProjection) -> int:
    return sum(1 for r in graph.roles for s in r.support if s.status is AcceptanceStatus.PENDING)


def test_an_asset_becoming_usable_is_reported_as_changed() -> None:
    graph = GRAPHS[index_of("realign")]
    holder = next(r for r in graph.roles if any(a.availability.value != "usable" for a in r.assets))
    asset = next(a for a in holder.assets if a.availability.value != "usable")
    usable = asset.model_copy(update={"availability": AssetAvailability.USABLE})
    changed = with_role(
        graph,
        holder.role_id,
        assets=tuple(usable if a.asset_id == asset.asset_id else a for a in holder.assets),
    )
    diff = diff_projections(graph, changed)
    assert [r.role_id for r in diff.roles] == [holder.role_id]
    (change,) = diff.roles[0].assets
    assert (change.change, change.availability_before, change.availability_after) == (
        ChangeKind.CHANGED,
        asset.availability.value,
        "usable",
    )


def test_a_new_feasibility_alone_is_reported_in_the_right_order() -> None:
    diff = diff_projections(BASE_GRAPH, BASE_GRAPH.model_copy(update={"feasibility": "feasible"}))
    assert (diff.feasibility_before, diff.feasibility_after) == (
        BASE_GRAPH.feasibility,
        "feasible",
    )
    assert diff.roles == ()


# ---- the API ----


def diff_url(from_run: str, from_scenario: str, to_run: str, to_scenario: str) -> str:
    return (
        f"{BASE}/capability-graph/diff?fromRunId={from_run}&fromScenarioId={from_scenario}"
        f"&toRunId={to_run}&toScenarioId={to_scenario}"
    )


def two_scenarios(client: TestClient) -> tuple[dict[str, Any], str, str]:
    run = new_run(client)
    ids = [s["scenarioId"] for s in run["run"]["scenarios"]]
    return run, ids[0], ids[1]


def test_with_the_flag_off_the_route_does_not_exist() -> None:
    for client in make_client(graph=False):
        run, first, second = two_scenarios(client)
        url = diff_url(run["runId"], first, run["runId"], second)
        assert client.get(url, headers=role("pl")).status_code == 404


def test_two_options_of_one_run_can_be_compared() -> None:
    for client in make_client(graph=True):
        run, first, second = two_scenarios(client)
        response = client.get(
            diff_url(run["runId"], first, run["runId"], second), headers=role("pl")
        )
        assert response.status_code == 200
        body = response.json()
        assert (body["fromScenarioId"], body["toScenarioId"]) == (first, second)
        direct = diff_projections(
            build_projection(
                dataset=DEMO,
                scenario=next(s for s in RUN.scenarios if s.scenario_id == first),
                as_of=AS_OF,
                run_id=run["runId"],
                snapshot_hash=run["run"]["metadata"]["snapshotHash"],
                rules_version=run["run"]["metadata"]["rulesVersion"],
            ),
            build_projection(
                dataset=DEMO,
                scenario=next(s for s in RUN.scenarios if s.scenario_id == second),
                as_of=AS_OF,
                run_id=run["runId"],
                snapshot_hash=run["run"]["metadata"]["snapshotHash"],
                rules_version=run["run"]["metadata"]["rulesVersion"],
            ),
        )
        assert body == direct.model_dump(mode="json", by_alias=True)


def test_a_run_compared_with_its_own_rerun_shows_no_change() -> None:
    for client in make_client(graph=True):
        first = new_run(client)
        second = new_run(client)
        sid = first["run"]["scenarios"][0]["scenarioId"]
        response = client.get(
            diff_url(first["runId"], sid, second["runId"], sid), headers=role("pl")
        )
        assert response.status_code == 200
        assert response.json()["roles"] == []


@pytest.mark.parametrize("who", ["member", "tno_hr", "admin"])
def test_other_roles_are_refused_and_cannot_tell_whether_the_runs_exist(who: str) -> None:
    for client in make_client(graph=True):
        run, first, second = two_scenarios(client)
        real = client.get(diff_url(run["runId"], first, run["runId"], second), headers=role(who))
        missing = client.get(diff_url("run-x", "S-1", "run-y", "S-2"), headers=role(who))
        assert real.status_code == missing.status_code == 403

        def body(r: Any) -> dict[str, Any]:
            return {k: v for k, v in r.json()["error"].items() if k != "requestId"}

        assert body(real) == body(missing)


def test_both_runs_are_audited_without_content() -> None:
    for client in make_client(graph=True):
        first = new_run(client)
        second = new_run(client)
        sid = first["run"]["scenarios"][0]["scenarioId"]
        client.get(diff_url(first["runId"], sid, second["runId"], sid), headers=role("pl"))
        events = client.get(f"{BASE}/audit?limit=50", headers=role("admin")).json()["events"]
        seen = {e["runId"] for e in events if e.get("detail") == "capability_graph_diff"}
        assert seen == {first["runId"], second["runId"]}


def test_errors_for_unknown_runs_scenarios_datasets_and_missing_parameters() -> None:
    for client in make_client(graph=True):
        run, first, second = two_scenarios(client)
        other = client.post(
            f"{BASE}/datasets/demo-extended/scenarios", json={}, headers=role("pl")
        ).json()
        other_sid = other["run"]["scenarios"][0]["scenarioId"]
        pl = role("pl")
        assert (
            client.get(diff_url("run-nope", first, run["runId"], second), headers=pl).status_code
            == 404
        )
        assert (
            client.get(
                diff_url(run["runId"], "S-nope", run["runId"], second), headers=pl
            ).status_code
            == 404
        )
        mismatch = client.get(diff_url(run["runId"], first, other["runId"], other_sid), headers=pl)
        assert mismatch.status_code == 422
        assert mismatch.json()["error"]["code"] == "TSTE_GRAPH_DIFF_MISMATCH"
        assert (
            client.get(f"{BASE}/capability-graph/diff?fromRunId=a", headers=pl).status_code == 422
        )
