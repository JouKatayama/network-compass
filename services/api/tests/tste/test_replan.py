import time
from datetime import date

import pytest
from pydantic import ValidationError

from app.tste.application.catalog import DISTRIBUTED_TEAM
from app.tste.domain.dataset import TsteDataset
from app.tste.domain.enums import EvidenceLevel, SupportType
from app.tste.domain.evaluation import ConstraintStatus
from app.tste.domain.generate import generate_scenarios
from app.tste.domain.models import SupportOffer
from app.tste.domain.reason_codes import ReasonCode
from app.tste.domain.replan import (
    EventType,
    ReplanEvent,
    apply_events,
    compute_impact,
)
from app.tste.domain.scenario import ScenarioPurpose, ScenarioRun, SearchConfig
from app.tste.fixtures.demo import AI_DESIGN, AS_OF, build_five_person_demo
from app.tste.fixtures.extended import build_extended_demo

DEMO = build_five_person_demo()


def replace(dataset: TsteDataset, **fields: object) -> TsteDataset:
    return TsteDataset(**{**dataset.__dict__, **fields})


def absent(person_id: str) -> ReplanEvent:
    return ReplanEvent(event_type=EventType.MEMBER_UNAVAILABLE, person_id=person_id)


def with_second_ai_expert(dataset: TsteDataset) -> TsteDataset:
    evidence = tuple(
        e.model_copy(update={"valid_until": date(2027, 12, 31)})
        if e.evidence_id == "ev-b-ai"
        else e
        for e in dataset.evidence
    )
    offer = SupportOffer(
        offer_id="offer-b-ai-review",
        expert_person_id="p-b",
        skill_ids=(AI_DESIGN,),
        support_type=SupportType.REVIEW,
        max_hours_per_week=2,
    )
    return replace(dataset, evidence=evidence, support_offers=(*dataset.support_offers, offer))


def assigned_people(run: ScenarioRun) -> set[str]:
    return {a.person_id for s in run.scenarios for a in s.proposal.assignments}


def test_senior_absence_shows_affected_role_and_missing_cover() -> None:
    """AT-05: the affected role, the (lack of) replacement Expert, and review needs are explicit."""
    events = (absent("p-a"),)
    impact = compute_impact(DEMO, apply_events(DEMO, events), DISTRIBUTED_TEAM, events, AS_OF)
    assert impact.affected_role_ids == ("role-ai-design",)
    assert any("不在" in reason for reason in impact.reasons)
    change = next(c for c in impact.constraint_changes if c.constraint_id.startswith("capacity:"))
    assert (change.before, change.after) == (ConstraintStatus.PASSED, ConstraintStatus.FAILED)
    assert impact.team_before is not None and impact.team_after is not None
    assert not impact.team_after.can_mark_executable
    # Nobody else can cover the AI-design skill itself, which must be said out loud ...
    assert not any(o.skill_id == AI_DESIGN for o in impact.expert_options)
    assert any(AI_DESIGN in need for need in impact.uncovered_needs)
    # ... while an authorised reviewer who is still available is offered for the final review.
    assert {o.expert_person_id for o in impact.expert_options if o.skill_id is None} == {"p-b"}
    assert all(o.expert_person_id != "p-a" for o in impact.expert_options)


def test_senior_absence_lists_replacement_experts_and_review_needs_when_they_exist() -> None:
    dataset = with_second_ai_expert(DEMO)
    events = (absent("p-a"),)
    impact = compute_impact(dataset, apply_events(dataset, events), DISTRIBUTED_TEAM, events, AS_OF)
    options = {(o.role_id, o.skill_id, o.expert_person_id) for o in impact.expert_options}
    assert ("role-ai-design", AI_DESIGN, "p-b") in options
    assert not any(AI_DESIGN in need for need in impact.uncovered_needs)
    assert any("最終レビュー" in text for text in impact.additional_review_requirements)


def test_absent_member_never_appears_in_regenerated_scenarios() -> None:
    after = apply_events(DEMO, (absent("p-a"),))
    for seed in range(4):
        run = generate_scenarios(after, AS_OF, SearchConfig(seed=seed))
        assert "p-a" not in assigned_people(run)
        for scenario in run.scenarios:
            assert all(r.offer_id != "offer-a-ai-review" for r in scenario.support_plan)


def test_events_never_mutate_the_original_dataset() -> None:
    before = DEMO.model_dump()
    apply_events(DEMO, (absent("p-a"),))
    assert DEMO.model_dump() == before


def test_demand_surge_beyond_anyone_capacity_explains_the_blocked_role() -> None:
    events = (
        ReplanEvent(
            event_type=EventType.DEMAND_SURGE,
            role_id="role-qa",
            extra_hours_per_week=40,
            extra_review_touchpoints=2,
        ),
    )
    after = apply_events(DEMO, events)
    run = generate_scenarios(after, AS_OF)
    assert run.scenarios == ()
    assert run.failure is not None
    assert run.failure.reason_code is ReasonCode.INFEASIBLE_HARD_CONSTRAINT
    assert run.failure.blocking_role_ids == ("role-qa",)
    impact = compute_impact(DEMO, after, DISTRIBUTED_TEAM, events, AS_OF)
    assert any("稼働 +40h/週" in reason for reason in impact.reasons)
    assert any("レビュー接点を週2回追加" in text for text in impact.additional_review_requirements)


def test_demand_surge_can_add_a_skill_that_changes_who_qualifies() -> None:
    events = (
        ReplanEvent(
            event_type=EventType.DEMAND_SURGE,
            role_id="role-qa",
            extra_skill_id=AI_DESIGN,
            extra_skill_min_level=EvidenceLevel.L3,
        ),
    )
    after = apply_events(DEMO, events)
    qa = next(r for r in after.roles if r.role_id == "role-qa")
    assert {s.skill_id for s in qa.required_skills} == {"ROL-QA", AI_DESIGN}
    impact = compute_impact(DEMO, after, DISTRIBUTED_TEAM, events, AS_OF)
    assert "role-qa" in impact.affected_role_ids


def test_location_change_updates_collaboration_metrics_only() -> None:
    events = (
        ReplanEvent(event_type=EventType.LOCATION_CHANGE, person_id="p-d", new_location="大阪"),
    )
    after = apply_events(DEMO, events)
    before_impact = compute_impact(DEMO, after, DISTRIBUTED_TEAM, events, AS_OF)
    assert before_impact.team_before is not None and before_impact.team_after is not None
    assert (
        before_impact.team_after.metrics.distinct_locations
        < before_impact.team_before.metrics.distinct_locations
    )
    assert before_impact.team_after.evaluation.counts.failed == (
        before_impact.team_before.evaluation.counts.failed
    )


def test_a_disclosed_stretch_wish_makes_growth_possible() -> None:
    """E5: only once the person discloses the wish does a Growth scenario appear."""
    no_wish = replace(DEMO, preferences=())
    before = generate_scenarios(no_wish, AS_OF)
    assert any(u.purpose is ScenarioPurpose.GROWTH for u in before.unavailable_purposes)
    event = ReplanEvent(event_type=EventType.STRETCH_WISH, person_id="p-c", skill_ids=(AI_DESIGN,))
    after = generate_scenarios(apply_events(no_wish, (event,)), AS_OF)
    assert any(ScenarioPurpose.GROWTH in s.purposes for s in after.scenarios)
    assert all(
        a.person_id == "p-c"
        for s in after.scenarios
        if s.metrics.stretch_roles
        for a in s.proposal.assignments
        if a.is_stretch
    )


def test_coordination_issue_changes_no_people_and_returns_working_agreements() -> None:
    """E4: improve collaboration without replacing anyone."""
    events = (ReplanEvent(event_type=EventType.COORDINATION_ISSUE),)
    assert apply_events(DEMO, events) == DEMO
    impact = compute_impact(DEMO, DEMO, DISTRIBUTED_TEAM, events, AS_OF)
    assert impact.operating_improvement is not None
    assert impact.operating_improvement.base_assignments == DISTRIBUTED_TEAM.assignments
    assert {"同期時間", "決定の記録"} <= {a.topic for a in impact.operating_improvement.actions}
    assert impact.constraint_changes == ()


def test_impact_without_a_current_team_is_empty_but_explains_the_event() -> None:
    events = (absent("p-a"),)
    impact = compute_impact(DEMO, apply_events(DEMO, events), None, events, AS_OF)
    assert impact.team_before is None and impact.affected_role_ids == ()
    assert impact.reasons


@pytest.mark.parametrize(
    "kwargs",
    [
        {"event_type": EventType.MEMBER_UNAVAILABLE},
        {"event_type": EventType.DEMAND_SURGE, "role_id": "role-qa"},
        {"event_type": EventType.DEMAND_SURGE, "extra_hours_per_week": 5},
        {"event_type": EventType.LOCATION_CHANGE, "person_id": "p-a"},
        {"event_type": EventType.STRETCH_WISH, "person_id": "p-a"},
    ],
)
def test_incomplete_events_are_rejected(kwargs: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        ReplanEvent.model_validate(kwargs)


def test_events_referring_to_unknown_people_or_roles_are_rejected() -> None:
    with pytest.raises(ValueError, match="unknown person_id"):
        apply_events(DEMO, (absent("ghost"),))
    with pytest.raises(ValueError, match="unknown role_id"):
        apply_events(
            DEMO,
            (
                ReplanEvent(
                    event_type=EventType.DEMAND_SURGE, role_id="role-ghost", extra_hours_per_week=1
                ),
            ),
        )


def test_replanning_is_reproducible() -> None:
    events = (absent("p-a"),)
    first = generate_scenarios(apply_events(DEMO, events), AS_OF, SearchConfig(seed=2))
    second = generate_scenarios(apply_events(DEMO, events), AS_OF, SearchConfig(seed=2))
    assert first.without_timing() == second.without_timing()
    assert (
        first.metadata.snapshot_hash
        != generate_scenarios(DEMO, AS_OF, SearchConfig(seed=2)).metadata.snapshot_hash
    )


def test_replanning_is_within_the_ten_second_target() -> None:
    """NFR-05."""
    dataset = build_extended_demo()
    events = (absent("p-ext-00"),)
    started = time.perf_counter()
    after = apply_events(dataset, events)
    run = generate_scenarios(after, AS_OF)
    compute_impact(dataset, after, None, events, AS_OF)
    assert time.perf_counter() - started < 10
    assert run.scenarios or run.failure
