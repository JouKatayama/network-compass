"""ADR-013 slice 2: five more What-if events, and keeping the team fixed."""

from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.tste.application.catalog import DISTRIBUTED_TEAM
from app.tste.domain.enums import AcceptanceStatus, EvidenceLevel
from app.tste.domain.evaluation import ConstraintStatus
from app.tste.domain.generate import generate_scenarios
from app.tste.domain.models import SupportRequest
from app.tste.domain.proposal import Assignment, TeamProposal
from app.tste.domain.replan import (
    STALE_SINCE,
    EventType,
    ReplanEvent,
    apply_events,
    compute_impact,
)
from app.tste.domain.scenario import Pin, SearchConfig
from app.tste.domain.snapshot import snapshot_hash
from app.tste.fixtures.demo import AI_DESIGN, AS_OF, build_five_person_demo
from tests.tste.test_decisions import BASE, client, role

__all__ = ["client"]

DEMO = build_five_person_demo()
REVIEW_OFFER = "offer-a-ai-review"


def event(kind: EventType, **fields: Any) -> ReplanEvent:
    return ReplanEvent(event_type=kind, **fields)


def impact_of(*events: ReplanEvent) -> Any:
    return compute_impact(DEMO, apply_events(DEMO, events), DISTRIBUTED_TEAM, events, AS_OF)


def status_after(impact: Any, constraint_id: str) -> tuple[Any, Any]:
    change = next(c for c in impact.constraint_changes if c.constraint_id == constraint_id)
    return change.before, change.after


# ---- validation ----


@pytest.mark.parametrize(
    "fields",
    [
        {"event_type": EventType.REVIEWER_UNAVAILABLE},
        {"event_type": EventType.SKILL_EVIDENCE_STALE, "skill_ids": (AI_DESIGN,)},
        {"event_type": EventType.SKILL_EVIDENCE_STALE, "person_id": "p-a"},
        {"event_type": EventType.MENTOR_PENDING},
        {"event_type": EventType.SYNCHRONOUS_WINDOW},
        {"event_type": EventType.SYNCHRONOUS_WINDOW, "core_hours_start": 10},
        {"event_type": EventType.SYNCHRONOUS_WINDOW, "core_hours_start": 15, "core_hours_end": 15},
        {"event_type": EventType.SYNCHRONOUS_WINDOW, "core_hours_start": 15, "core_hours_end": 10},
    ],
)
def test_incomplete_events_are_rejected(fields: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        ReplanEvent(**fields)


@pytest.mark.parametrize(
    "bad",
    [
        event(EventType.REVIEWER_UNAVAILABLE, person_id="p-ghost"),
        event(EventType.MENTOR_PENDING, offer_id="offer-ghost"),
        event(EventType.SKILL_EVIDENCE_STALE, person_id="p-ghost", skill_ids=(AI_DESIGN,)),
    ],
)
def test_unknown_people_and_offers_are_rejected(bad: ReplanEvent) -> None:
    with pytest.raises(ValueError, match="unknown"):
        apply_events(DEMO, (bad,))


# ---- reviewer_unavailable ----


def test_a_reviewer_who_can_no_longer_review_reopens_the_review_condition() -> None:
    impact = impact_of(event(EventType.REVIEWER_UNAVAILABLE, person_id="p-a"))
    assert status_after(impact, "reviewer:task-design-review") == (
        ConstraintStatus.PASSED,
        ConstraintStatus.PENDING_CONFIRMATION,
    )
    assert "role-ai-design" in impact.affected_role_ids
    assert any("レビュー" in r for r in impact.reasons)


def test_the_unavailable_reviewer_is_not_offered_as_the_replacement() -> None:
    impact = impact_of(event(EventType.REVIEWER_UNAVAILABLE, person_id="p-a"))
    assert impact.additional_review_requirements
    assert all(option.expert_person_id != "p-a" for option in impact.expert_options)
    assert any(option.expert_person_id == "p-b" for option in impact.expert_options)


def test_reviewer_unavailable_changes_only_that_person_and_not_the_original() -> None:
    after = apply_events(DEMO, (event(EventType.REVIEWER_UNAVAILABLE, person_id="p-a"),))
    assert {p.person_id for p in after.persons if p.can_serve_as_approver} == {"p-b"}
    assert {p.person_id for p in DEMO.persons if p.can_serve_as_approver} == {"p-a", "p-b"}
    assert after.capacity == DEMO.capacity and after.evidence == DEMO.evidence


# ---- skill_evidence_stale ----


def test_stale_evidence_reads_as_unconfirmed_never_as_unable() -> None:
    impact = impact_of(
        event(EventType.SKILL_EVIDENCE_STALE, person_id="p-a", skill_ids=(AI_DESIGN,))
    )
    before, after = status_after(impact, f"skill:role-ai-design:{AI_DESIGN}")
    assert before is ConstraintStatus.PASSED
    assert after is ConstraintStatus.PENDING_CONFIRMATION
    # pending is not a failure (HC-T4)
    assert after not in {ConstraintStatus.FAILED}
    assert any("能力不足ではなく" in r for r in impact.reasons)


def test_stale_evidence_touches_only_the_named_skill_of_the_named_person() -> None:
    after = apply_events(
        DEMO, (event(EventType.SKILL_EVIDENCE_STALE, person_id="p-a", skill_ids=(AI_DESIGN,)),)
    )
    changed = [
        (b.person_id, b.skill_id)
        for a, b in zip(after.evidence, DEMO.evidence, strict=True)
        if a != b
    ]
    assert changed == [("p-a", AI_DESIGN)]
    assert all(e.level is not EvidenceLevel.UNKNOWN for e in after.evidence if e.person_id == "p-a")
    stale = next(e for e in after.evidence if e.person_id == "p-a" and e.skill_id == AI_DESIGN)
    assert stale.valid_until == STALE_SINCE and stale.is_expired(AS_OF)


# ---- synchronous_window ----


def test_a_new_sync_window_for_everyone_shrinks_the_shared_hours() -> None:
    impact = impact_of(event(EventType.SYNCHRONOUS_WINDOW, core_hours_start=13, core_hours_end=15))
    assert impact.operating_improvement is not None
    assert impact.operating_improvement.friction.min_core_overlap_hours == 2


def test_a_sync_window_for_one_person_changes_only_that_person() -> None:
    after = apply_events(
        DEMO,
        (
            event(
                EventType.SYNCHRONOUS_WINDOW, person_id="p-d", core_hours_start=9, core_hours_end=12
            ),
        ),
    )
    for new, old in zip(after.capacity, DEMO.capacity, strict=True):
        if old.person_id == "p-d":
            assert (new.work_context.core_hours_start, new.work_context.core_hours_end) == (9, 12)
        else:
            assert new == old


# ---- mentor_pending ----


def request(request_id: str, offer: str, status: AcceptanceStatus) -> SupportRequest:
    return SupportRequest(
        request_id=request_id,
        offer_id=offer,
        role_id="role-ai-design",
        hours_per_week=1,
        acceptance_status=status,
    )


def test_an_accepted_offer_goes_back_to_waiting_but_others_stay_as_they_were() -> None:
    base = DEMO.model_copy(
        update={
            "support_requests": (
                request("r1", REVIEW_OFFER, AcceptanceStatus.ACCEPTED),
                request("r2", "offer-b-mentor", AcceptanceStatus.ACCEPTED),
                request("r3", REVIEW_OFFER, AcceptanceStatus.DECLINED),
            )
        }
    )
    after = apply_events(base, (event(EventType.MENTOR_PENDING, offer_id=REVIEW_OFFER),))
    states = {r.request_id: r.acceptance_status for r in after.support_requests}
    assert states == {
        "r1": AcceptanceStatus.PENDING,
        "r2": AcceptanceStatus.ACCEPTED,
        "r3": AcceptanceStatus.DECLINED,
    }


def test_pending_support_is_not_counted_as_confirmed_hours() -> None:
    from app.tste.domain.assemble import assemble

    team = TeamProposal(
        assignments=(
            *DISTRIBUTED_TEAM.assignments[:1],
            Assignment(role_id="role-ai-design", person_id="p-c", is_stretch=True),
        )
    )
    base = DEMO.model_copy(
        update={"support_requests": (request("r1", REVIEW_OFFER, AcceptanceStatus.ACCEPTED),)}
    )
    confirmed = assemble(base, team, AS_OF).evaluation.confirmed_support_hours_by_role
    pending = apply_events(base, (event(EventType.MENTOR_PENDING, offer_id=REVIEW_OFFER),))
    after = assemble(pending, team, AS_OF).evaluation.confirmed_support_hours_by_role
    assert sum(confirmed.values()) > sum(after.values()) == 0


def test_mentor_pending_with_no_request_changes_nothing() -> None:
    assert apply_events(DEMO, (event(EventType.MENTOR_PENDING, offer_id=REVIEW_OFFER),)) == DEMO


# ---- keep_team_fixed ----


def people(scenario: Any) -> set[tuple[str, str]]:
    return {(a.role_id, a.person_id) for a in scenario.proposal.assignments}


def test_keeping_the_team_fixed_makes_every_scenario_use_todays_people() -> None:
    config = SearchConfig(keep_team_fixed=True)
    run = generate_scenarios(DEMO, AS_OF, config, current_team=DISTRIBUTED_TEAM)
    today = {(a.role_id, a.person_id) for a in DISTRIBUTED_TEAM.assignments}
    assert run.scenarios
    assert all(people(s) == today for s in run.scenarios)


def test_without_it_the_search_may_move_people() -> None:
    run = generate_scenarios(DEMO, AS_OF, SearchConfig(), current_team=DISTRIBUTED_TEAM)
    today = {(a.role_id, a.person_id) for a in DISTRIBUTED_TEAM.assignments}
    assert any(people(s) != today for s in run.scenarios)


def test_keeping_the_team_fixed_needs_a_current_team() -> None:
    with pytest.raises(ValueError, match="current team"):
        generate_scenarios(DEMO, AS_OF, SearchConfig(keep_team_fixed=True), current_team=None)


def test_a_pin_that_disagrees_with_the_current_team_is_refused() -> None:
    config = SearchConfig(keep_team_fixed=True, pins=(Pin(role_id="role-qa", person_id="p-a"),))
    with pytest.raises(ValueError, match="conflicts"):
        generate_scenarios(DEMO, AS_OF, config, current_team=DISTRIBUTED_TEAM)


def test_a_pin_that_agrees_is_accepted() -> None:
    config = SearchConfig(keep_team_fixed=True, pins=(Pin(role_id="role-qa", person_id="p-d"),))
    assert generate_scenarios(DEMO, AS_OF, config, current_team=DISTRIBUTED_TEAM).scenarios


def test_the_setting_is_part_of_what_a_run_is_reproduced_from() -> None:
    fixed = snapshot_hash(DEMO, AS_OF, SearchConfig(keep_team_fixed=True))
    assert fixed != snapshot_hash(DEMO, AS_OF, SearchConfig())
    assert fixed == snapshot_hash(DEMO, AS_OF, SearchConfig(keep_team_fixed=True))


# ---- API ----


def run_for(client: TestClient, **body: Any) -> Any:
    return client.post(f"{BASE}/datasets/demo-five/scenarios", json=body, headers=role("pl"))


def recompute(client: TestClient, run_id: str, **body: Any) -> Any:
    return client.post(f"{BASE}/scenarios/{run_id}/recompute", json=body, headers=role("pl"))


def test_api_keeps_the_team_fixed_and_remembers_it_on_recompute(client: TestClient) -> None:
    fixed = run_for(client, keepTeamFixed=True)
    assert fixed.status_code == 201
    body = fixed.json()
    assert body["config"]["keepTeamFixed"] is True
    today = {(a.role_id, a.person_id) for a in DISTRIBUTED_TEAM.assignments}
    assert all(
        {(a["roleId"], a["personId"]) for a in s["proposal"]["assignments"]} == today
        for s in body["run"]["scenarios"]
    )
    inherited = recompute(client, body["runId"], seed=1).json()["after"]
    assert inherited["config"]["keepTeamFixed"] is True
    released = recompute(client, body["runId"], keepTeamFixed=False).json()["after"]
    assert released["config"]["keepTeamFixed"] is False


def test_api_refuses_keep_team_fixed_when_there_is_no_current_team(client: TestClient) -> None:
    response = client.post(
        f"{BASE}/datasets/demo-extended/scenarios",
        json={"keepTeamFixed": True},
        headers=role("pl"),
    )
    assert response.status_code == 422


def test_api_applies_the_new_events_and_explains_them(client: TestClient) -> None:
    base = run_for(client).json()
    cases: list[tuple[dict[str, Any], str]] = [
        ({"eventType": "reviewer_unavailable", "personId": "p-a"}, "レビュー"),
        (
            {"eventType": "skill_evidence_stale", "personId": "p-a", "skillIds": [AI_DESIGN]},
            "期限切れ",
        ),
        ({"eventType": "synchronous_window", "coreHoursStart": 13, "coreHoursEnd": 15}, "同期"),
        ({"eventType": "mentor_pending", "offerId": REVIEW_OFFER}, "保留"),
    ]
    for payload, word in cases:
        response = recompute(client, base["runId"], events=[payload])
        assert response.status_code == 201, (payload, response.text)
        result = response.json()
        assert any(word in reason for reason in result["impact"]["reasons"])
        assert result["after"]["appliedEvents"][0]["eventType"] == payload["eventType"]


@pytest.mark.parametrize(
    "payload",
    [
        {"eventType": "reviewer_unavailable"},
        {"eventType": "mentor_pending", "offerId": "offer-ghost"},
        {"eventType": "synchronous_window", "coreHoursStart": 15, "coreHoursEnd": 10},
        {"eventType": "synchronous_window", "coreHoursStart": 10, "coreHoursEnd": 99},
    ],
)
def test_api_rejects_incomplete_new_events(client: TestClient, payload: dict[str, Any]) -> None:
    base = run_for(client).json()
    assert recompute(client, base["runId"], events=[payload]).status_code == 422


def test_a_reviewer_event_changes_the_review_constraint_in_the_response(client: TestClient) -> None:
    base = run_for(client).json()
    result = recompute(
        client, base["runId"], events=[{"eventType": "reviewer_unavailable", "personId": "p-a"}]
    ).json()
    changes = {
        c["constraintId"]: (c["before"], c["after"]) for c in result["impact"]["constraintChanges"]
    }
    assert changes["reviewer:task-design-review"] == ("passed", "pending_confirmation")


def test_stale_date_is_far_in_the_past() -> None:
    assert date(2020, 1, 1) > STALE_SINCE
