"""UI-29: one scenario's weekly demand against permitted hours, as totals and per role.

Nothing is said about one person: no utilisation per person, no "overloaded" label, no absence.
Unmeasured permitted hours are neither zero nor unlimited, so they make a week "unknown", not a
peak (HC-T4). Adjustment candidates are fixed templates with no numbers (HC-T5).
"""

import json
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.tste.domain.capacity_plan import CANDIDATE_KINDS, CapacityPlan, capacity_plan
from app.tste.domain.dataset import TsteDataset
from app.tste.domain.generate import generate_scenarios
from app.tste.domain.models import Period
from app.tste.domain.scenario import Scenario
from app.tste.fixtures.demo import AS_OF, build_five_person_demo
from tests.tste.test_decisions import BASE, client, new_run, role

__all__ = ["client"]

DEMO = build_five_person_demo()
RUN = generate_scenarios(DEMO, AS_OF)
SCENARIO = RUN.scenarios[0]
PERIOD = DEMO.projects[0].period


def plan(dataset: TsteDataset = DEMO, scenario: Scenario = SCENARIO) -> CapacityPlan:
    return capacity_plan(dataset, scenario, PERIOD)


def assigned_people(scenario: Scenario = SCENARIO) -> list[str]:
    return sorted({a.person_id for a in scenario.proposal.assignments})


def with_hours(hours: float, dataset: TsteDataset = DEMO) -> TsteDataset:
    return dataset.model_copy(
        update={
            "capacity": tuple(
                c.model_copy(update={"available_hours_per_week": hours}) for c in dataset.capacity
            )
        }
    )


def test_weeks_cover_the_project_seven_days_at_a_time() -> None:
    weeks = plan().weeks
    assert weeks[0].week_start == PERIOD.start
    assert weeks[-1].week_end == PERIOD.end
    for before, after in zip(weeks, weeks[1:], strict=False):
        assert after.week_start == before.week_start + timedelta(days=7)
        assert before.week_end == before.week_start + timedelta(days=6)


def test_demand_is_the_active_roles_and_permitted_is_each_assigned_person_once() -> None:
    week = plan().weeks[0]
    assert week.demand_hours == sum(r.capacity_hours_per_week for r in DEMO.roles)
    windows = {c.person_id: c.available_hours_per_week for c in DEMO.capacity}
    assert week.permitted_hours == sum(windows[p] for p in assigned_people())
    assert week.unmeasured_people == 0


def test_a_week_is_a_peak_only_when_demand_exceeds_what_is_permitted() -> None:
    demand = plan().weeks[0].demand_hours
    people = len(assigned_people())
    exactly = with_hours(demand / people)
    assert {w.state for w in plan(exactly).weeks} == {"within"}
    short = with_hours(demand / people - 0.5)
    result = plan(short)
    assert {w.state for w in result.weeks} == {"peak"}
    assert result.peak_weeks == len(result.weeks) and result.unknown_weeks == 0


def test_unmeasured_hours_make_a_week_unknown_not_a_peak() -> None:
    first = assigned_people()[0]
    short = with_hours(1)
    missing = short.model_copy(
        update={"capacity": tuple(c for c in short.capacity if c.person_id != first)}
    )
    result = plan(missing)
    assert {w.state for w in result.weeks} == {"unknown"}
    assert result.weeks[0].unmeasured_people == 1
    assert result.peak_weeks == 0 and result.candidates == ()


def test_unmeasured_people_do_not_make_a_week_a_peak_when_demand_already_fits() -> None:
    first = assigned_people()[0]
    roomy = with_hours(60)
    missing = roomy.model_copy(
        update={"capacity": tuple(c for c in roomy.capacity if c.person_id != first)}
    )
    assert {w.state for w in plan(missing).weeks} == {"within"}


def test_permitted_hours_count_only_in_the_weeks_their_window_covers() -> None:
    later = PERIOD.start + timedelta(days=14)
    shifted = with_hours(1).model_copy(
        update={
            "capacity": tuple(
                c.model_copy(update={"period": Period(start=later, end=PERIOD.end)})
                for c in with_hours(1).capacity
            )
        }
    )
    weeks = plan(shifted).weeks
    assert [w.state for w in weeks[:2]] == ["unknown", "unknown"]
    assert weeks[0].permitted_hours == 0 and weeks[0].unmeasured_people == len(assigned_people())
    assert weeks[2].state == "peak"


def test_a_role_outside_a_week_asks_nothing_of_it() -> None:
    first = DEMO.roles[0]
    end = PERIOD.start + timedelta(days=6)
    early = DEMO.model_copy(
        update={
            "roles": (
                first.model_copy(update={"period": Period(start=PERIOD.start, end=end)}),
                *DEMO.roles[1:],
            )
        }
    )
    weeks = plan(early).weeks
    assert weeks[0].demand_hours - weeks[1].demand_hours == first.capacity_hours_per_week


def test_an_unassigned_role_still_asks_for_its_hours() -> None:
    dropped = SCENARIO.proposal.assignments[0].role_id
    fewer = SCENARIO.model_copy(
        update={
            "proposal": SCENARIO.proposal.model_copy(
                update={
                    "assignments": tuple(
                        a for a in SCENARIO.proposal.assignments if a.role_id != dropped
                    )
                }
            )
        }
    )
    result = plan(scenario=fewer)
    assert result.weeks[0].unassigned_roles == 1
    assert result.weeks[0].demand_hours == plan().weeks[0].demand_hours
    load = next(r for r in result.roles if r.role_id == dropped)
    assert load.allocated_hours_per_week is None


def test_roles_carry_their_hours_and_support_kept_apart_by_acceptance() -> None:
    assert SCENARIO.support_plan  # the seed's first scenario drafts support
    result = plan()
    assert {r.role_id for r in result.roles} == {r.role_id for r in DEMO.roles}
    for load in result.roles:
        demand = next(r for r in DEMO.roles if r.role_id == load.role_id)
        assert load.demand_hours_per_week == demand.capacity_hours_per_week
        assert load.support_confirmed_hours == 0  # nothing has been accepted in the seed
    assert sum(r.support_pending_hours for r in result.roles) == sum(
        s.hours_per_week for s in SCENARIO.support_plan
    )


def test_candidates_point_at_the_roles_of_a_peak_week_and_carry_no_numbers() -> None:
    result = plan(with_hours(1))
    assert len(result.candidates) == result.peak_weeks
    for candidate in result.candidates:
        assert candidate.kinds == CANDIDATE_KINDS
        assert set(candidate.role_ids) <= {r.role_id for r in DEMO.roles}
        assert set(type(candidate).model_fields) == {"week_start", "role_ids", "kinds"}


def test_nothing_is_said_about_one_person() -> None:
    text = plan(with_hours(1)).model_dump_json()
    for person in DEMO.persons:
        assert person.person_id not in text and person.pseudonym not in text
    for word in ("utilization", "utilisation", "overload", "absence", "leave", "score", "rank"):
        assert word not in text.lower()


# ---- the route ------------------------------------------------------------------------------


def test_the_route_answers_for_a_scenario_in_the_run(client: TestClient) -> None:
    run = new_run(client)
    scenario_id = run["run"]["scenarios"][0]["scenarioId"]
    response = client.get(
        f"{BASE}/scenarios/{run['runId']}/capacity",
        params={"scenarioId": scenario_id},
        headers=role("pl"),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["scenarioId"] == scenario_id
    assert body["weeks"][0]["weekStart"] == run["project"]["period"]["start"]
    assert {"demandHours", "permittedHours", "unmeasuredPeople", "state"} <= set(body["weeks"][0])


@pytest.mark.parametrize("who", ["member", "tno_hr", "admin"])
def test_only_those_who_may_see_the_run_may_see_its_weeks(client: TestClient, who: str) -> None:
    run = new_run(client)
    response = client.get(
        f"{BASE}/scenarios/{run['runId']}/capacity",
        params={"scenarioId": run["run"]["scenarios"][0]["scenarioId"]},
        headers=role(who),
    )
    assert response.status_code == 403


def test_an_unknown_run_or_scenario_is_not_found_and_the_reading_is_audited(
    client: TestClient,
) -> None:
    run = new_run(client)
    ghost = client.get(
        f"{BASE}/scenarios/run-ghost/capacity", params={"scenarioId": "x"}, headers=role("pl")
    )
    assert ghost.status_code == 404
    missing = client.get(
        f"{BASE}/scenarios/{run['runId']}/capacity",
        params={"scenarioId": "S-NOPE"},
        headers=role("pl"),
    )
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "TSTE_SCENARIO_NOT_FOUND"
    assert (
        client.get(f"{BASE}/scenarios/{run['runId']}/capacity", headers=role("pl")).status_code
        == 422
    )
    events = client.get(f"{BASE}/audit?limit=200", headers=role("admin")).json()["events"]
    assert any(e["detail"] == "capacity_plan" for e in events)
    assert "permittedHours" not in json.dumps(events)


def test_the_weeks_of_a_dataset_with_several_projects_cover_every_project(
    client: TestClient,
) -> None:
    """FR-TSTE-08.6: not only the first project's period."""
    created = client.post(f"{BASE}/datasets/demo-extended/scenarios", json={}, headers=role("pl"))
    assert created.status_code == 201, created.text
    run = created.json()
    overview = client.get(f"{BASE}/datasets/demo-extended/overview", headers=role("pl")).json()
    periods = [p["period"] for p in overview["projects"]]
    assert len(periods) > 1
    response = client.get(
        f"{BASE}/scenarios/{run['runId']}/capacity",
        params={"scenarioId": run["run"]["scenarios"][0]["scenarioId"]},
        headers=role("pl"),
    )
    assert response.status_code == 200, response.text
    weeks = response.json()["weeks"]
    assert weeks[0]["weekStart"] <= min(p["start"] for p in periods)
    assert weeks[-1]["weekEnd"] >= max(p["end"] for p in periods) or len(weeks) == 60
