"""TSTE-008 Slice C: the Executive Overview never shows a number that was not measured."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.tste.domain.decision import DecisionKind, DecisionRecord
from app.tste.domain.enums import AcceptanceStatus
from app.tste.domain.generate import generate_scenarios
from app.tste.domain.governance import TsteRole
from app.tste.domain.kpi import (
    KIND_OF,
    Indicator,
    IndicatorId,
    IndicatorKind,
    computed_indicators,
    not_measured_indicators,
    recorded_indicators,
)
from app.tste.domain.models import SupportRequest
from app.tste.domain.personal import StoredSupportRequest
from app.tste.fixtures.demo import AS_OF, build_five_person_demo
from tests.tste.test_decisions import BASE, SECRET, client, decide, role, scenario
from tests.tste.test_personal import AI_OFFER, DS, answer, new_run, send
from tests.tste.test_schema_forbidden_fields import FORBIDDEN_TOKENS, tokens

__all__ = ["client"]

T0 = datetime(2026, 11, 17, 9, 0, tzinfo=UTC)


def by_id(indicators: tuple[Indicator, ...]) -> dict[IndicatorId, Indicator]:
    return {i.indicator_id: i for i in indicators}


def decision(run_id: str, at: datetime, decision_id: str = "d1") -> DecisionRecord:
    return DecisionRecord(
        decision_id=decision_id,
        run_id=run_id,
        scenario_id=None,
        kind=DecisionKind.HOLD,
        rationale="保留",
        decided_by_role=TsteRole.PL,
        decided_by_id=None,
        created_at=at,
        snapshot_hash="h",
    )


def support(
    status: AcceptanceStatus, asked: datetime, answered: datetime | None
) -> StoredSupportRequest:
    return StoredSupportRequest(
        request=SupportRequest(
            request_id="r1",
            offer_id="o1",
            role_id="role-x",
            hours_per_week=2,
            acceptance_status=status,
        ),
        dataset_id=DS,
        requested_by_role=TsteRole.PL,
        created_at=asked,
        answered_at=answered,
    )


# ---- the model: a number only where something was measured ---------------------------------------


def test_every_indicator_has_exactly_one_kind() -> None:
    assert set(KIND_OF) == set(IndicatorId)
    assert {i.indicator_id for i in not_measured_indicators()} == {
        i for i, kind in KIND_OF.items() if kind is IndicatorKind.NOT_MEASURED
    }


@pytest.mark.parametrize("field", ["value", "minimum", "sample_size"])
def test_an_unmeasured_indicator_cannot_carry_a_number(field: str) -> None:
    with pytest.raises(ValidationError, match="not measured"):
        Indicator(
            indicator_id=IndicatorId.FINANCIAL_BENEFIT,
            kind=IndicatorKind.NOT_MEASURED,
            **dict[str, Any]({field: 1.0 if field != "sample_size" else 3}),
        )


@pytest.mark.parametrize(
    "fields",
    [
        {"kind": IndicatorKind.RECORDED},
        {"minimum": 1.0},
        {"minimum": 3.0, "maximum": 1.0},
        {"value": 1.0, "minimum": 0.0, "maximum": 2.0},
    ],
)
def test_inconsistent_indicators_are_rejected(fields: dict[str, Any]) -> None:
    base: dict[str, Any] = {
        "indicator_id": IndicatorId.VERIFIED_SKILL_COVERAGE,
        "kind": IndicatorKind.COMPUTED,
    }
    with pytest.raises(ValidationError):
        Indicator(**{**base, **fields})


def test_indicator_names_carry_no_person_scoring_vocabulary() -> None:
    names = [i.value for i in IndicatorId] + list(Indicator.model_fields)
    assert [n for n in names if tokens(n) & FORBIDDEN_TOKENS] == []


# ---- computed from the latest run only -----------------------------------------------------------


def test_with_no_run_nothing_is_computed_and_nothing_is_zero() -> None:
    for indicator in computed_indicators(None):
        assert indicator.kind is IndicatorKind.COMPUTED
        assert (indicator.value, indicator.minimum, indicator.maximum) == (None, None, None)


def test_computed_values_come_from_the_scenarios_of_that_run() -> None:
    run = generate_scenarios(build_five_person_demo(), AS_OF)
    found = by_id(computed_indicators(run))
    scenarios = run.scenarios
    assert found[IndicatorId.SCENARIOS_OFFERED].value == len(scenarios)
    assert found[IndicatorId.PURPOSES_COVERED].value == len(
        {p for s in scenarios for p in s.purposes}
    )
    coverage = [s.metrics.verified_skill_coverage for s in scenarios]
    assert found[IndicatorId.VERIFIED_SKILL_COVERAGE].minimum == min(coverage)
    assert found[IndicatorId.VERIFIED_SKILL_COVERAGE].maximum == max(coverage)
    open_items = [s.metrics.unconfirmed_items for s in scenarios]
    assert found[IndicatorId.UNCONFIRMED_ITEMS].minimum == min(open_items)
    assert found[IndicatorId.UNCONFIRMED_ITEMS].maximum == max(open_items)
    assert found[IndicatorId.SCENARIOS_WITH_UNFILLED_CRITICAL_ROLE].value == 0


def test_scenarios_with_an_unfilled_critical_role_are_counted() -> None:
    run = generate_scenarios(build_five_person_demo(), AS_OF)
    broken = run.scenarios[0].model_copy(
        update={
            "evaluation": run.scenarios[0].evaluation.model_copy(
                update={"unfilled_critical_role_ids": ("role-x",)}
            )
        }
    )
    found = by_id(
        computed_indicators(run.model_copy(update={"scenarios": (broken, *run.scenarios[1:])}))
    )
    assert found[IndicatorId.SCENARIOS_WITH_UNFILLED_CRITICAL_ROLE].value == 1


def test_a_run_that_found_no_scenario_reports_zero_scenarios_and_no_ranges() -> None:
    run = generate_scenarios(build_five_person_demo(), AS_OF).model_copy(update={"scenarios": ()})
    found = by_id(computed_indicators(run))
    assert found[IndicatorId.SCENARIOS_OFFERED].value == 0
    assert found[IndicatorId.VERIFIED_SKILL_COVERAGE].minimum is None


# ---- recorded from this system's own records -----------------------------------------------------


def test_decision_lead_time_is_the_median_of_the_first_decision_per_run() -> None:
    created = {"run-a": T0, "run-b": T0, "run-c": T0}
    decisions = [
        decision("run-a", T0 + timedelta(seconds=300), "d1"),
        decision("run-a", T0 + timedelta(seconds=90), "d2"),  # earliest on run-a counts
        decision("run-b", T0 + timedelta(seconds=600), "d3"),
        decision("run-b", T0 + timedelta(seconds=9000), "d4"),  # later decisions do not count
        decision("run-c", T0 + timedelta(seconds=10000), "d6"),
        decision("run-other", T0 + timedelta(seconds=1), "d5"),  # another dataset: out of scope
    ]
    found = by_id(recorded_indicators(created, decisions, []))
    lead = found[IndicatorId.DECISION_LEAD_TIME_SECONDS]
    assert (lead.value, lead.sample_size) == (600.0, 3)  # median(90, 600, 10000), not the mean
    assert found[IndicatorId.DECISIONS_RECORDED].value == 5


def test_a_decision_stamped_before_its_run_is_read_as_zero_not_negative() -> None:
    found = by_id(
        recorded_indicators({"run-a": T0}, [decision("run-a", T0 - timedelta(seconds=5))], [])
    )
    assert found[IndicatorId.DECISION_LEAD_TIME_SECONDS].value == 0


def test_without_a_decision_the_lead_time_is_unmeasured_but_the_count_is_a_real_zero() -> None:
    found = by_id(recorded_indicators({"run-a": T0}, [], []))
    assert found[IndicatorId.DECISION_LEAD_TIME_SECONDS].value is None
    assert found[IndicatorId.DECISION_LEAD_TIME_SECONDS].sample_size is None
    assert found[IndicatorId.DECISIONS_RECORDED].value == 0


def test_naive_database_times_are_read_as_utc() -> None:
    created = {"run-a": T0.replace(tzinfo=None)}
    found = by_id(recorded_indicators(created, [decision("run-a", T0 + timedelta(seconds=60))], []))
    assert found[IndicatorId.DECISION_LEAD_TIME_SECONDS].value == 60


def test_acceptance_share_counts_only_answered_requests() -> None:
    requests = [
        support(AcceptanceStatus.ACCEPTED, T0, T0 + timedelta(seconds=100)),
        support(AcceptanceStatus.ACCEPTED, T0, T0 + timedelta(seconds=300)),
        support(AcceptanceStatus.DECLINED, T0, T0 + timedelta(seconds=200)),
        support(AcceptanceStatus.PENDING, T0, None),
    ]
    found = by_id(recorded_indicators({}, [], requests))
    share = found[IndicatorId.SUPPORT_ACCEPTANCE_SHARE]
    assert (share.value, share.sample_size) == (2 / 3, 3)
    response = found[IndicatorId.SUPPORT_RESPONSE_TIME_SECONDS]
    assert (response.value, response.sample_size) == (200.0, 3)


def test_only_pending_requests_leave_the_share_unmeasured_not_zero() -> None:
    found = by_id(recorded_indicators({}, [], [support(AcceptanceStatus.PENDING, T0, None)]))
    assert found[IndicatorId.SUPPORT_ACCEPTANCE_SHARE].value is None
    assert found[IndicatorId.SUPPORT_RESPONSE_TIME_SECONDS].value is None


# ---- the API: roles, privacy and what a fresh environment shows ---------------------------------


def kpi(client: TestClient, who: str = "pl", dataset: str = DS) -> Any:
    return client.get(f"{BASE}/datasets/{dataset}/kpi", headers=role(who))


def indicator_map(body: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {i["indicatorId"]: i for i in body["indicators"]}


@pytest.mark.parametrize("who", ["pl", "staffing", "tno_hr"])
def test_decision_makers_and_the_organisation_can_see_the_overview(
    client: TestClient, who: str
) -> None:
    assert kpi(client, who).status_code == 200


@pytest.mark.parametrize("who", ["member", "admin"])
def test_members_and_admins_are_refused_and_the_attempt_is_audited(
    client: TestClient, who: str
) -> None:
    response = kpi(client, who)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "TSTE_FORBIDDEN"
    events = client.get(f"{BASE}/audit?limit=50", headers=role("admin")).json()["events"]
    assert any(e["action"] == "view_kpi" and e["outcome"] == "denied" for e in events)


def test_viewing_the_overview_is_audited(client: TestClient) -> None:
    kpi(client, "tno_hr")
    events = client.get(f"{BASE}/audit?limit=50", headers=role("admin")).json()["events"]
    assert any(
        e["action"] == "view_kpi" and e["outcome"] == "allowed" and e["actorRole"] == "tno_hr"
        for e in events
    )


def test_unknown_dataset_is_404(client: TestClient) -> None:
    assert kpi(client, dataset="nope").status_code == 404


def test_a_fresh_environment_has_no_numbers_except_real_zero_counts(client: TestClient) -> None:
    body = kpi(client).json()
    assert body["basedOnRunId"] is None and body["runsRecorded"] == 0
    assert body["dataClass"] == "synthetic"
    numbers = {
        key: i["value"]
        for key, i in indicator_map(body).items()
        if i["value"] is not None or i["minimum"] is not None
    }
    assert numbers == {"decisions_recorded": 0}


def test_the_unmeasured_indicators_stay_empty_even_after_use(client: TestClient) -> None:
    run = new_run(client)
    decide(client, run["runId"], {"kind": "hold", "rationale": "保留"})
    found = indicator_map(kpi(client).json())
    unmeasured = [i for i in found.values() if i["kind"] == "not_measured"]
    assert len(unmeasured) == 6
    for i in unmeasured:
        assert (i["value"], i["minimum"], i["maximum"], i["sampleSize"]) == (None, None, None, None)


def test_after_a_run_and_a_decision_the_overview_reflects_them(client: TestClient) -> None:
    run = new_run(client)
    decide(client, run["runId"], {"kind": "hold", "rationale": "保留"})
    body = kpi(client).json()
    found = indicator_map(body)
    assert body["basedOnRunId"] == run["runId"] and body["runsRecorded"] == 1
    assert found["scenarios_offered"]["value"] == len(run["run"]["scenarios"])
    assert found["decisions_recorded"]["value"] == 1
    assert found["decision_lead_time_seconds"]["sampleSize"] == 1
    assert found["decision_lead_time_seconds"]["value"] >= 0


def test_the_computed_figures_follow_the_latest_run(client: TestClient) -> None:
    first = new_run(client)
    second = new_run(client)
    body = kpi(client).json()
    assert body["runsRecorded"] == 2
    assert body["basedOnRunId"] == second["runId"] != first["runId"]


def test_the_acceptance_share_follows_the_experts_answer(client: TestClient) -> None:
    run = new_run(client)
    request_id = send(client, run["runId"]).json()["requestId"]
    assert indicator_map(kpi(client).json())["support_acceptance_share"]["value"] is None
    assert answer(client, request_id, "accept").status_code == 200
    share = indicator_map(kpi(client).json())["support_acceptance_share"]
    assert (share["value"], share["sampleSize"]) == (1.0, 1)


def test_a_dataset_only_counts_its_own_runs_and_decisions(client: TestClient) -> None:
    run = new_run(client)
    decide(client, run["runId"], {"kind": "hold", "rationale": "保留"})
    other = kpi(client, dataset="demo-extended").json()
    assert other["runsRecorded"] == 0 and other["basedOnRunId"] is None
    assert indicator_map(other)["decisions_recorded"]["value"] == 0


def test_the_overview_exposes_no_person_role_or_free_text(client: TestClient) -> None:
    run = new_run(client)
    sent = send(client, run["runId"]).json()
    answer(client, sent["requestId"], "accept")
    chosen = scenario(run, "delivery")
    decide(
        client,
        run["runId"],
        {"kind": "hold", "scenarioId": chosen["scenarioId"], "rationale": SECRET},
    )
    response = kpi(client, "tno_hr")
    text = response.text
    assert SECRET not in text
    for fragment in ("p-a", "p-b", "p-c", "さん（架空）", "role-", "offer-", AI_OFFER):
        assert fragment not in text, fragment

    def keys(value: Any) -> set[str]:
        if isinstance(value, dict):
            return set(value) | {k for v in value.values() for k in keys(v)}
        if isinstance(value, list):
            return {k for v in value for k in keys(v)}
        return set()

    assert [k for k in keys(response.json()) if tokens(k) & FORBIDDEN_TOKENS] == []


def test_a_request_taken_back_is_left_out_of_the_acceptance_share() -> None:
    """FR-TSTE-14.3: a revoked acceptance is not an acceptance, and a withdrawn request is not
    an answer to count. Both answers still count for the response time."""
    revoked = support(AcceptanceStatus.ACCEPTED, T0, T0 + timedelta(seconds=100))
    revoked = revoked.model_copy(update={"revoked_at": T0 + timedelta(seconds=500)})
    withdrawn = support(AcceptanceStatus.DECLINED, T0, T0 + timedelta(seconds=300))
    withdrawn = withdrawn.model_copy(update={"withdrawn_at": T0 + timedelta(seconds=400)})
    requests = [
        support(AcceptanceStatus.ACCEPTED, T0, T0 + timedelta(seconds=200)),
        support(AcceptanceStatus.DECLINED, T0, T0 + timedelta(seconds=250)),
        revoked,
        withdrawn,
    ]
    found = by_id(recorded_indicators({}, [], requests))
    share = found[IndicatorId.SUPPORT_ACCEPTANCE_SHARE]
    assert (share.value, share.sample_size) == (1 / 2, 2)
    assert found[IndicatorId.SUPPORT_RESPONSE_TIME_SECONDS].sample_size == 4


def test_when_every_answer_was_taken_back_the_share_is_unmeasured_not_zero() -> None:
    revoked = support(AcceptanceStatus.ACCEPTED, T0, T0 + timedelta(seconds=100))
    revoked = revoked.model_copy(update={"revoked_at": T0 + timedelta(seconds=500)})
    found = by_id(recorded_indicators({}, [], [revoked]))
    assert found[IndicatorId.SUPPORT_ACCEPTANCE_SHARE].value is None
