from datetime import date

import pytest

from app.tste.domain.dataset import TsteDataset
from app.tste.domain.diff import ChangeStatus, diff_runs
from app.tste.domain.edit import evaluate_team
from app.tste.domain.evaluation import SkillCoverageStatus
from app.tste.domain.generate import generate_scenarios
from app.tste.domain.proposal import Assignment, RuleConfirmation, TeamProposal
from app.tste.domain.reason_codes import ReasonCode
from app.tste.domain.replan import EventType, ReplanEvent, apply_events
from app.tste.domain.scenario import (
    Exclusion,
    ObjectivePolicy,
    Pin,
    ScenarioPurpose,
    ScenarioRun,
    SearchConfig,
)
from app.tste.fixtures.demo import AI_DESIGN, AS_OF, build_five_person_demo

DEMO = build_five_person_demo()
NO_WISH = TsteDataset(**{**DEMO.__dict__, "preferences": ()})


def people(run: ScenarioRun) -> set[str]:
    return {a.person_id for s in run.scenarios for a in s.proposal.assignments}


def person_in(run: ScenarioRun, role_id: str) -> set[str]:
    return {
        a.person_id for s in run.scenarios for a in s.proposal.assignments if a.role_id == role_id
    }


# ---- required criteria and weights (FR-033) --------------------------------------------------


def test_verified_only_never_uses_unconfirmed_or_stretch_candidates() -> None:
    run = generate_scenarios(DEMO, AS_OF, SearchConfig(policy=ObjectivePolicy(verified_only=True)))
    for scenario in run.scenarios:
        assert not any(a.is_stretch for a in scenario.proposal.assignments)
        statuses = {s.status for c in scenario.evaluation.coverage for s in c.skills}
        assert statuses <= {SkillCoverageStatus.MET, SkillCoverageStatus.NOT_ASSIGNED}
    assert run.scenarios or run.failure is not None


def test_verified_only_that_cannot_be_met_explains_why() -> None:
    """In the demo no fully verified team exists; the failure must name the criteria."""
    run = generate_scenarios(DEMO, AS_OF, SearchConfig(policy=ObjectivePolicy(verified_only=True)))
    assert run.scenarios == ()
    assert run.failure is not None
    assert run.failure.reason_code is ReasonCode.INFEASIBLE_HARD_CONSTRAINT
    assert "必須基準" in run.failure.detail
    assert run.failure.safe_alternatives


def test_peak_utilization_cap_is_a_required_criterion() -> None:
    run = generate_scenarios(
        DEMO, AS_OF, SearchConfig(policy=ObjectivePolicy(max_peak_utilization=0.7))
    )
    assert all(s.metrics.peak_utilization <= 0.7 for s in run.scenarios)
    strict = generate_scenarios(
        DEMO, AS_OF, SearchConfig(policy=ObjectivePolicy(max_peak_utilization=0.2))
    )
    assert strict.scenarios == () and strict.failure is not None


def test_policy_is_part_of_the_snapshot() -> None:
    base = generate_scenarios(DEMO, AS_OF).metadata.snapshot_hash
    for policy in (
        ObjectivePolicy(load_weight=3),
        ObjectivePolicy(verified_only=True),
        ObjectivePolicy(max_peak_utilization=0.9),
    ):
        changed = generate_scenarios(DEMO, AS_OF, SearchConfig(policy=policy))
        assert changed.metadata.snapshot_hash != base


def test_weights_change_the_exploration_without_breaking_hard_constraints() -> None:
    for policy in (
        ObjectivePolicy(pending_weight=0),
        ObjectivePolicy(load_weight=5, location_weight=5),
        ObjectivePolicy(stretch_weight=0),
    ):
        run = generate_scenarios(DEMO, AS_OF, SearchConfig(policy=policy))
        assert run.scenarios
        assert all(not s.evaluation.failures for s in run.scenarios)


def test_policy_values_are_bounded() -> None:
    with pytest.raises(ValueError):
        ObjectivePolicy(load_weight=-1)
    with pytest.raises(ValueError):
        ObjectivePolicy(max_peak_utilization=0)


# ---- pin and exclude (FR-038) -------------------------------------------------------------


def test_pinned_member_is_in_every_scenario() -> None:
    run = generate_scenarios(
        DEMO, AS_OF, SearchConfig(pins=(Pin(role_id="role-customer", person_id="p-c"),))
    )
    assert run.scenarios
    assert person_in(run, "role-customer") == {"p-c"}


def test_pinning_an_optional_role_forces_it_to_be_filled() -> None:
    run = generate_scenarios(
        DEMO, AS_OF, SearchConfig(pins=(Pin(role_id="role-knowledge", person_id="p-b"),))
    )
    assert run.scenarios
    assert all(
        any(a.role_id == "role-knowledge" and a.person_id == "p-b" for a in s.proposal.assignments)
        for s in run.scenarios
    )


def test_excluded_person_is_never_considered() -> None:
    run = generate_scenarios(DEMO, AS_OF, SearchConfig(exclusions=(Exclusion(person_id="p-a"),)))
    assert "p-a" not in people(run)


def test_role_scoped_exclusion_only_affects_that_role() -> None:
    run = generate_scenarios(
        DEMO,
        AS_OF,
        SearchConfig(exclusions=(Exclusion(person_id="p-c", role_id="role-qa"),)),
    )
    assert "p-c" not in person_in(run, "role-qa")


def test_an_impossible_pin_is_explained_not_silently_ignored() -> None:
    after = apply_events(
        DEMO, (ReplanEvent(event_type=EventType.MEMBER_UNAVAILABLE, person_id="p-a"),)
    )
    run = generate_scenarios(
        after, AS_OF, SearchConfig(pins=(Pin(role_id="role-ai-design", person_id="p-a"),))
    )
    assert run.scenarios == ()
    assert run.failure is not None
    assert run.failure.reason_code is ReasonCode.INFEASIBLE_HARD_CONSTRAINT
    assert "role-ai-design" in run.failure.blocking_role_ids
    assert "固定" in run.failure.detail


@pytest.mark.parametrize(
    "config",
    [
        SearchConfig(pins=(Pin(role_id="role-ghost", person_id="p-a"),)),
        SearchConfig(pins=(Pin(role_id="role-qa", person_id="ghost"),)),
        SearchConfig(
            pins=(Pin(role_id="role-qa", person_id="p-c"), Pin(role_id="role-qa", person_id="p-d"))
        ),
        SearchConfig(exclusions=(Exclusion(person_id="ghost"),)),
        SearchConfig(exclusions=(Exclusion(person_id="p-a", role_id="role-ghost"),)),
    ],
)
def test_invalid_pins_and_exclusions_are_rejected(config: SearchConfig) -> None:
    with pytest.raises(ValueError):
        generate_scenarios(DEMO, AS_OF, config)


def test_pins_and_exclusions_are_part_of_the_snapshot() -> None:
    base = generate_scenarios(DEMO, AS_OF).metadata.snapshot_hash
    pinned = generate_scenarios(
        DEMO, AS_OF, SearchConfig(pins=(Pin(role_id="role-customer", person_id="p-c"),))
    )
    excluded = generate_scenarios(
        DEMO, AS_OF, SearchConfig(exclusions=(Exclusion(person_id="p-e"),))
    )
    assert len({base, pinned.metadata.snapshot_hash, excluded.metadata.snapshot_hash}) == 3


# ---- run diff ---------------------------------------------------------------------------------


def test_identical_runs_have_no_differences() -> None:
    run = generate_scenarios(DEMO, AS_OF)
    diff = diff_runs(run, run)
    assert not diff.snapshot_changed
    assert {c.status for c in diff.purposes} == {ChangeStatus.UNCHANGED}


def test_diff_reports_moved_assignments_and_metric_changes() -> None:
    before = generate_scenarios(DEMO, AS_OF)
    after = generate_scenarios(
        DEMO, AS_OF, SearchConfig(pins=(Pin(role_id="role-customer", person_id="p-c"),))
    )
    diff = diff_runs(before, after)
    assert diff.snapshot_changed
    moved = [m for c in diff.purposes for m in c.assignment_changes]
    assert moved, "pinning role-customer to p-c must move at least one purpose's team"
    assert all(m.after_person_id == "p-c" for m in moved if m.role_id == "role-customer")
    assert any(m.role_id == "role-customer" for m in moved)
    for change in diff.purposes:
        for delta in change.metric_deltas:
            assert delta.before != delta.after


def test_diff_reports_a_purpose_that_appears() -> None:
    no_wish = generate_scenarios(NO_WISH, AS_OF)
    event = ReplanEvent(event_type=EventType.STRETCH_WISH, person_id="p-c", skill_ids=(AI_DESIGN,))
    after = generate_scenarios(apply_events(NO_WISH, (event,)), AS_OF)
    growth = next(
        c for c in diff_runs(no_wish, after).purposes if c.purpose is ScenarioPurpose.GROWTH
    )
    assert growth.status is ChangeStatus.APPEARED
    assert growth.before_scenario_id is None and growth.after_scenario_id


# ---- manual edit (AT-10) --------------------------------------------------------------------


def team(*pairs: tuple[str, str], stretch: tuple[str, ...] = ()) -> TeamProposal:
    return TeamProposal(
        assignments=tuple(
            Assignment(role_id=r, person_id=p, is_stretch=r in stretch) for r, p in pairs
        ),
        confirmations=(RuleConfirmation(role_id="role-ai-design", rule_index=0, person_id="p-a"),),
    )


def test_a_confirmed_edit_can_be_marked_executable() -> None:
    result = evaluate_team(
        DEMO,
        TeamProposal(
            assignments=(
                Assignment(role_id="role-customer", person_id="p-a", hours_per_week=4),
                Assignment(role_id="role-ai-design", person_id="p-a"),
                Assignment(role_id="role-requirements", person_id="p-b"),
                Assignment(role_id="role-qa", person_id="p-c"),
            ),
            confirmations=(
                RuleConfirmation(role_id="role-ai-design", rule_index=0, person_id="p-a"),
            ),
        ),
        AS_OF,
    )
    assert result.can_mark_executable
    assert result.blocking == ()


def test_editing_into_a_violation_is_blocked_and_explained_immediately() -> None:
    edited = team(
        ("role-customer", "p-a"),
        ("role-ai-design", "p-a"),
        ("role-requirements", "p-b"),
        ("role-qa", "p-c"),
    )
    result = evaluate_team(DEMO, edited, AS_OF)
    assert not result.can_mark_executable
    assert any(f.constraint_id == "capacity:role-ai-design" for f in result.blocking)
    assert all(f.remedies for f in result.blocking)


def test_an_unfilled_critical_role_blocks_the_edit() -> None:
    result = evaluate_team(DEMO, team(("role-customer", "p-a")), AS_OF)
    assert not result.can_mark_executable
    assert {"fill:role-ai-design", "fill:role-qa", "fill:role-requirements"} <= {
        f.constraint_id for f in result.blocking
    }


def test_a_stretch_edit_drafts_unaccepted_support_and_stays_non_executable() -> None:
    edited = team(
        ("role-customer", "p-a"),
        ("role-ai-design", "p-c"),
        ("role-requirements", "p-b"),
        ("role-qa", "p-d"),
        stretch=("role-ai-design",),
    )
    result = evaluate_team(DEMO, edited, AS_OF)
    assert result.support_plan
    assert result.metrics.support_hours_confirmed == 0
    assert not result.can_mark_executable


def test_an_edit_naming_an_unknown_person_is_an_error() -> None:
    with pytest.raises(ValueError, match="unknown person_id"):
        evaluate_team(DEMO, team(("role-qa", "ghost")), AS_OF)


def test_evaluate_team_uses_the_given_date() -> None:
    expired = evaluate_team(DEMO, team(("role-ai-design", "p-b")), date(2026, 11, 9))
    assert any(
        r.constraint_id.startswith("skill:role-ai-design")
        and r.status.value == "pending_confirmation"
        for r in expired.evaluation.results
    )
