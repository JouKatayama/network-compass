"""ADR-013 slice 1: S6 Re:Align First keeps today's members and changes how they work."""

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
from app.tste.application.catalog import DISTRIBUTED_TEAM
from app.tste.domain.diff import ChangeStatus, diff_runs
from app.tste.domain.enums import AcceptanceStatus
from app.tste.domain.evaluation import Feasibility
from app.tste.domain.generate import generate_scenarios
from app.tste.domain.proposal import Assignment, TeamProposal
from app.tste.domain.reason_codes import REASON_CATALOG, ReasonCode
from app.tste.domain.scenario import (
    EffectDirection,
    Exclusion,
    InterventionKind,
    InterventionStatus,
    Scenario,
    ScenarioPurpose,
    ScenarioRun,
    SearchConfig,
)
from app.tste.fixtures.demo import AS_OF, build_five_person_demo
from tests.tste.test_decisions import BASE, decide, role

DEMO = build_five_person_demo()
REALIGN = ScenarioPurpose.REALIGN


def run_with(
    *, realign: bool, team: TeamProposal | None = DISTRIBUTED_TEAM, **kw: Any
) -> ScenarioRun:
    config = kw.pop("config", None)
    return generate_scenarios(DEMO, AS_OF, config, current_team=team, realign=realign, **kw)


def s6_of(run: ScenarioRun) -> Scenario:
    return next(s for s in run.scenarios if REALIGN in s.purposes)


def people(proposal: TeamProposal) -> set[tuple[str, str]]:
    return {(a.role_id, a.person_id) for a in proposal.assignments}


# ---- domain --------------------------------------------------------------------------------


def test_nothing_changes_while_the_switch_is_off() -> None:
    run = run_with(realign=False)
    assert all(REALIGN not in s.purposes for s in run.scenarios)
    assert all(u.purpose is not REALIGN for u in run.unavailable_purposes)
    assert all(s.interventions == () and s.expected_effects == () for s in run.scenarios)


def test_switching_on_adds_s6_without_touching_the_other_scenarios() -> None:
    off, on = run_with(realign=False), run_with(realign=True)
    others = tuple(s for s in on.scenarios if REALIGN not in s.purposes)
    assert others == off.scenarios
    assert on.metadata.snapshot_hash == off.metadata.snapshot_hash


def test_s6_keeps_exactly_the_current_members() -> None:
    s6 = s6_of(run_with(realign=True))
    assert people(s6.proposal) == people(DISTRIBUTED_TEAM)
    assert s6.human_decision_required is True


def test_s6_is_not_merged_into_a_scenario_with_the_same_members() -> None:
    first = run_with(realign=False)
    delivery = next(s for s in first.scenarios if ScenarioPurpose.DELIVERY in s.purposes)
    run = run_with(realign=True, team=delivery.proposal)
    s6 = s6_of(run)
    assert people(s6.proposal) == people(delivery.proposal)
    assert s6.scenario_id != delivery.scenario_id
    assert s6.purposes == (REALIGN,)
    assert any(ScenarioPurpose.DELIVERY in s.purposes for s in run.scenarios)


def test_s6_proposes_changes_to_the_way_of_working_only() -> None:
    s6 = s6_of(run_with(realign=True))
    kinds = {i.kind for i in s6.interventions}
    assert {InterventionKind.DECISION_LOG, InterventionKind.DEFINITION_OF_DONE} <= kinds
    assert len({i.intervention_id for i in s6.interventions}) == len(s6.interventions)
    roles_with_dod = {
        i.role_id for i in s6.interventions if i.kind is InterventionKind.DEFINITION_OF_DONE
    }
    assert {a.role_id for a in DISTRIBUTED_TEAM.assignments} <= roles_with_dod


def test_effects_are_directions_labelled_as_hypotheses_never_numbers() -> None:
    s6 = s6_of(run_with(realign=True))
    assert s6.expected_effects
    for effect in s6.expected_effects:
        assert effect.confidence == "hypothesis"
        assert isinstance(effect.direction, EffectDirection)
        assert set(effect.model_dump()) == {"metric", "direction", "confidence"}
    review = [e for e in s6.expected_effects if e.metric == "reviewer_time_commitment"]
    assert review and review[0].direction is EffectDirection.WORSEN


def test_unanswered_support_is_never_counted_as_confirmed() -> None:
    first = run_with(realign=False)
    growth = next(s for s in first.scenarios if ScenarioPurpose.GROWTH in s.purposes)
    pending = [r for r in growth.support_plan if r.acceptance_status is AcceptanceStatus.PENDING]
    assert pending, "the demo's growth scenario depends on a pending expert"
    s6 = s6_of(run_with(realign=True, team=growth.proposal))
    mentor = [i for i in s6.interventions if i.kind is InterventionKind.MENTOR_REVIEW]
    assert len(mentor) == len(s6.support_plan)
    assert all(i.status is InterventionStatus.PENDING_ACCEPTANCE for i in mentor)
    assert s6.evaluation.feasibility is not Feasibility.FEASIBLE
    assert s6.metrics.support_hours_confirmed == 0


def test_without_a_current_team_s6_says_why_instead_of_inventing_one() -> None:
    run = run_with(realign=True, team=None)
    assert all(REALIGN not in s.purposes for s in run.scenarios)
    (missing,) = [u for u in run.unavailable_purposes if u.purpose is REALIGN]
    assert missing.reason_code is ReasonCode.NO_BASELINE_TEAM
    assert (
        missing.safe_alternatives == REASON_CATALOG[ReasonCode.NO_BASELINE_TEAM].safe_alternatives
    )


def test_excluding_a_current_member_makes_s6_unavailable() -> None:
    config = SearchConfig(exclusions=(Exclusion(person_id="p-d"),))
    run = run_with(realign=True, config=config)
    assert all(REALIGN not in s.purposes for s in run.scenarios)
    (blocked,) = [u for u in run.unavailable_purposes if u.purpose is REALIGN]
    assert blocked.reason_code is ReasonCode.INFEASIBLE_HARD_CONSTRAINT


def test_a_current_team_that_breaks_a_hard_rule_is_not_called_workable() -> None:
    broken = TeamProposal(
        assignments=tuple(
            Assignment(role_id=a.role_id, person_id="p-e") for a in DISTRIBUTED_TEAM.assignments
        )
    )
    run = run_with(realign=True, team=broken)
    assert all(REALIGN not in s.purposes for s in run.scenarios)
    (blocked,) = [u for u in run.unavailable_purposes if u.purpose is REALIGN]
    assert blocked.reason_code is ReasonCode.INFEASIBLE_HARD_CONSTRAINT


def test_a_required_peak_load_limit_applies_to_the_current_team_too() -> None:
    """Other scenarios stay under the limit; the current team (peak 100%) does not."""
    strict = SearchConfig.model_validate({"policy": {"max_peak_utilization": 0.9}})
    run = run_with(realign=True, config=strict)
    assert run.scenarios and run.failure is None
    assert all(REALIGN not in s.purposes for s in run.scenarios)
    (blocked,) = [u for u in run.unavailable_purposes if u.purpose is REALIGN]
    assert blocked.reason_code is ReasonCode.INFEASIBLE_HARD_CONSTRAINT
    lenient = SearchConfig.model_validate({"policy": {"max_peak_utilization": 1.0}})
    assert any(REALIGN in s.purposes for s in run_with(realign=True, config=lenient).scenarios)


def test_s6_is_reproducible() -> None:
    assert run_with(realign=True).without_timing() == run_with(realign=True).without_timing()


def test_the_diff_reports_s6_appearing_and_disappearing() -> None:
    off, on = run_with(realign=False), run_with(realign=True)
    change = next(c for c in diff_runs(off, on).purposes if c.purpose is REALIGN)
    assert change.status is ChangeStatus.APPEARED
    change = next(c for c in diff_runs(on, off).purposes if c.purpose is REALIGN)
    assert change.status is ChangeStatus.DISAPPEARED


# ---- API and the switch ---------------------------------------------------------------------


def make_app_client(enabled: bool) -> Iterator[TestClient]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    app = create_app(
        settings=ApiSettings(environment=ApiEnvironment.TEST, tste_v3_scenarios=enabled),
        session_factory=sessionmaker(engine, expire_on_commit=False),
    )
    with TestClient(app) as client:
        yield client
    engine.dispose()


@pytest.fixture
def off_client() -> Iterator[TestClient]:
    yield from make_app_client(False)


@pytest.fixture
def on_client() -> Iterator[TestClient]:
    yield from make_app_client(True)


def new_run(client: TestClient) -> dict[str, Any]:
    response = client.post(f"{BASE}/datasets/demo-five/scenarios", json={}, headers=role("pl"))
    assert response.status_code == 201
    body: dict[str, Any] = response.json()
    return body


def api_s6(body: dict[str, Any]) -> dict[str, Any] | None:
    return next((s for s in body["run"]["scenarios"] if "realign" in s["purposes"]), None)


def test_the_switch_is_off_by_default() -> None:
    assert ApiSettings().tste_v3_scenarios is False


@pytest.mark.parametrize(
    ("value", "expected"), [("1", True), ("true", True), ("", False), ("0", False)]
)
def test_the_switch_comes_from_the_environment(
    monkeypatch: pytest.MonkeyPatch, value: str, expected: bool
) -> None:
    monkeypatch.setenv("NETWORK_COMPASS_TSTE_V3_SCENARIOS", value)
    assert ApiSettings.from_environment().tste_v3_scenarios is expected


def test_api_without_the_switch_returns_only_the_existing_scenarios(off_client: TestClient) -> None:
    body = new_run(off_client)
    assert api_s6(body) is None
    assert all(u["purpose"] != "realign" for u in body["run"]["unavailablePurposes"])


def test_api_with_the_switch_returns_s6_with_interventions(on_client: TestClient) -> None:
    body = new_run(on_client)
    s6 = api_s6(body)
    assert s6 is not None
    assert s6["interventions"] and s6["expectedEffects"]
    assert {i["status"] for i in s6["interventions"]} <= {
        "proposed",
        "pending_acceptance",
        "pending_approval",
        "confirmed",
    }
    assert {a["personId"] for a in s6["proposal"]["assignments"]} == {
        a.person_id for a in DISTRIBUTED_TEAM.assignments
    }


def test_the_stored_run_keeps_s6_on_reload(on_client: TestClient) -> None:
    run_id = new_run(on_client)["runId"]
    reloaded = on_client.get(f"{BASE}/scenarios/{run_id}", headers=role("pl")).json()
    assert api_s6(reloaded) is not None


def test_a_person_can_be_asked_about_s6_but_nothing_is_placed(on_client: TestClient) -> None:
    body = new_run(on_client)
    s6 = api_s6(body)
    assert s6 is not None
    response = decide(
        on_client, body["runId"], {"kind": "recommend", "scenarioId": s6["scenarioId"]}
    )
    assert response.status_code == 201
    body = response.json()
    decision = body["decision"]
    assert {a["personId"] for a in decision["finalAssignments"]} == {
        a.person_id for a in DISTRIBUTED_TEAM.assignments
    }
    assert body["status"] in {"recorded", "awaiting_confirmations"}


def test_s6_output_has_no_scores_rankings_or_relationship_fields(on_client: TestClient) -> None:
    from tests.tste.test_schema_forbidden_fields import FORBIDDEN_TOKENS, tokens

    s6 = api_s6(new_run(on_client))
    assert s6 is not None

    def keys(value: Any) -> set[str]:
        if isinstance(value, dict):
            return set(value) | {k for v in value.values() for k in keys(v)}
        if isinstance(value, list):
            return {k for v in value for k in keys(v)}
        return set()

    assert not [k for k in keys(s6) if tokens(k) & FORBIDDEN_TOKENS]
