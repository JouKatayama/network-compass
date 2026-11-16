import random
from datetime import date

import pytest

from app.tste.domain.constraints import evaluate
from app.tste.domain.dataset import TsteDataset
from app.tste.domain.enums import (
    AcceptanceStatus,
    Purpose,
    Severity,
    SupportType,
)
from app.tste.domain.evaluation import (
    ConstraintResult,
    ConstraintStatus,
    Evaluation,
    Feasibility,
    SkillCoverageStatus,
)
from app.tste.domain.models import SupportOffer, SupportRequest
from app.tste.domain.proposal import Assignment, RuleConfirmation, TeamProposal
from app.tste.domain.reason_codes import REASON_CATALOG, ReasonCode
from app.tste.fixtures.demo import AI_DESIGN, AS_OF, build_five_person_demo
from app.tste.fixtures.extended import build_extended_demo

DEMO = build_five_person_demo()


def replace(dataset: TsteDataset, **fields: object) -> TsteDataset:
    return TsteDataset(**{**dataset.__dict__, **fields})


def proposal(
    *pairs: tuple[str, str], stretch: tuple[str, ...] = (), confirm: bool = True
) -> TeamProposal:
    return TeamProposal(
        assignments=tuple(
            Assignment(role_id=role, person_id=person, is_stretch=role in stretch)
            for role, person in pairs
        ),
        confirmations=(
            (RuleConfirmation(role_id="role-ai-design", rule_index=0, person_id="p-a"),)
            if confirm
            else ()
        ),
    )


def ok_proposal(confirm: bool = True) -> TeamProposal:
    base = proposal(
        ("role-customer", "p-a"),
        ("role-ai-design", "p-a"),
        ("role-requirements", "p-b"),
        ("role-qa", "p-c"),
        confirm=confirm,
    )
    assignments = tuple(
        a.model_copy(update={"hours_per_week": 4}) if a.role_id == "role-customer" else a
        for a in base.assignments
    )
    return base.model_copy(update={"assignments": assignments})


def result(evaluation: Evaluation, constraint_id: str) -> ConstraintResult:
    return next(r for r in evaluation.results if r.constraint_id == constraint_id)


def test_fully_confirmed_proposal_is_executable() -> None:
    evaluation = evaluate(DEMO, ok_proposal(), AS_OF)
    assert evaluation.feasibility is Feasibility.FEASIBLE
    assert evaluation.is_executable
    assert evaluation.counts.failed == evaluation.counts.pending_confirmation == 0


def test_unapproved_rule_means_awaiting_approval_not_executable() -> None:
    """AT-03: a required approval/qualification is never assumed."""
    evaluation = evaluate(DEMO, ok_proposal(confirm=False), AS_OF)
    assert evaluation.feasibility is Feasibility.AWAITING_APPROVAL
    assert not evaluation.is_executable
    assert result(evaluation, "rule:role-ai-design:0").status is ConstraintStatus.REQUIRES_APPROVAL


def test_no_evidence_record_is_pending_not_failed() -> None:
    evaluation = evaluate(DEMO, proposal(("role-ai-design", "p-d")), AS_OF)
    skill = result(evaluation, f"skill:role-ai-design:{AI_DESIGN}")
    assert skill.status is ConstraintStatus.PENDING_CONFIRMATION
    assert skill.reason_code is ReasonCode.INSUFFICIENT_EVIDENCE


def test_unknown_evidence_is_pending_and_never_called_lacking() -> None:
    """AT-04."""
    evaluation = evaluate(DEMO, proposal(("role-ai-design", "p-e")), AS_OF)
    skill = result(evaluation, f"skill:role-ai-design:{AI_DESIGN}")
    assert skill.status is ConstraintStatus.PENDING_CONFIRMATION
    assert "ev-e-ai" in skill.evidence_refs
    coverage = evaluation.coverage[1].skills[0]
    assert coverage.status is SkillCoverageStatus.UNCONFIRMED
    assert coverage.verified_level is None


def test_expired_evidence_is_pending_reconfirmation() -> None:
    evaluation = evaluate(DEMO, proposal(("role-ai-design", "p-b")), AS_OF)
    skill = result(evaluation, f"skill:role-ai-design:{AI_DESIGN}")
    assert skill.status is ConstraintStatus.PENDING_CONFIRMATION
    assert skill.evidence_refs == ("ev-b-ai",)


def test_verified_but_below_required_is_a_failure() -> None:
    evaluation = evaluate(DEMO, proposal(("role-ai-design", "p-c")), AS_OF)
    skill = result(evaluation, f"skill:role-ai-design:{AI_DESIGN}")
    assert skill.status is ConstraintStatus.FAILED
    assert evaluation.coverage[1].skills[0].status is SkillCoverageStatus.BELOW_REQUIRED


def test_manual_edit_into_violation_is_detected_immediately() -> None:
    """AT-10: swapping in an under-qualified person can never be executable."""
    before = evaluate(DEMO, ok_proposal(), AS_OF)
    edited = TeamProposal(
        assignments=tuple(
            a.model_copy(update={"person_id": "p-c"}) if a.role_id == "role-ai-design" else a
            for a in ok_proposal().assignments
        ),
        confirmations=ok_proposal().confirmations,
    )
    after = evaluate(DEMO, edited, AS_OF)
    assert before.is_executable
    assert after.feasibility is Feasibility.INFEASIBLE
    assert not after.is_executable
    assert any(f.constraint_id.startswith("skill:role-ai-design") for f in after.failures)


def test_dual_role_overload_fails_capacity() -> None:
    both = proposal(("role-customer", "p-a"), ("role-ai-design", "p-a"))
    evaluation = evaluate(DEMO, both, AS_OF)
    capacity = result(evaluation, "capacity:role-ai-design")
    assert capacity.status is ConstraintStatus.FAILED
    assert "26" in capacity.message


def test_missing_capacity_record_is_pending_and_uncovered_period_fails() -> None:
    no_capacity = replace(DEMO, capacity=tuple(c for c in DEMO.capacity if c.person_id != "p-a"))
    pending = evaluate(no_capacity, proposal(("role-customer", "p-a")), AS_OF)
    assert result(pending, "capacity:role-customer").status is ConstraintStatus.PENDING_CONFIRMATION

    short = DEMO.capacity[0].model_copy(
        update={"period": DEMO.capacity[0].period.model_copy(update={"end": date(2026, 12, 31)})}
    )
    short_ds = replace(DEMO, capacity=(short, *DEMO.capacity[1:]))
    failed = evaluate(short_ds, proposal(("role-customer", "p-a")), AS_OF)
    assert result(failed, "capacity:role-customer").status is ConstraintStatus.FAILED


def test_unfilled_critical_role_fails_but_noncritical_does_not() -> None:
    partial = proposal(("role-customer", "p-a"))
    evaluation = evaluate(DEMO, partial, AS_OF)
    assert set(evaluation.unfilled_critical_role_ids) == {
        "role-ai-design",
        "role-requirements",
        "role-qa",
    }
    assert "role-knowledge" not in evaluation.unfilled_critical_role_ids
    assert result(evaluation, "fill:role-qa").status is ConstraintStatus.FAILED
    assert all(r.constraint_id != "fill:role-knowledge" for r in evaluation.results)


def test_person_without_purpose_scope_is_rejected() -> None:
    persons = tuple(
        p.model_copy(update={"approved_scope": (Purpose.GROWTH_SUPPORT,)})
        if p.person_id == "p-a"
        else p
        for p in DEMO.persons
    )
    evaluation = evaluate(replace(DEMO, persons=persons), ok_proposal(), AS_OF)
    assert evaluation.feasibility is Feasibility.INFEASIBLE
    assert result(evaluation, "scope:role-customer").status is ConstraintStatus.FAILED


def test_evidence_not_allowed_for_purpose_is_ignored() -> None:
    restricted = tuple(
        e.model_copy(update={"allowed_purposes": (Purpose.GROWTH_SUPPORT,)})
        if e.evidence_id == "ev-a-ai"
        else e
        for e in DEMO.evidence
    )
    evaluation = evaluate(
        replace(DEMO, evidence=restricted), proposal(("role-ai-design", "p-a")), AS_OF
    )
    skill = result(evaluation, f"skill:role-ai-design:{AI_DESIGN}")
    assert skill.status is ConstraintStatus.PENDING_CONFIRMATION


def test_soft_skill_shortfall_is_reported_in_coverage_not_as_constraint() -> None:
    qa = DEMO.roles[3]
    soft = qa.model_copy(
        update={
            "required_skills": tuple(
                s.model_copy(update={"severity": Severity.SOFT}) for s in qa.required_skills
            )
        }
    )
    roles = (*DEMO.roles[:3], soft, DEMO.roles[4])
    evaluation = evaluate(replace(DEMO, roles=roles), proposal(("role-qa", "p-e")), AS_OF)
    assert all(not r.constraint_id.startswith("skill:role-qa") for r in evaluation.results)
    qa_cov = next(c for c in evaluation.coverage if c.role_id == "role-qa")
    assert qa_cov.skills[0].status is SkillCoverageStatus.UNCONFIRMED


def stretch_dataset(
    status: AcceptanceStatus | None, *, revoked: bool = False, with_pref: bool = True
) -> TsteDataset:
    offers = (
        *DEMO.support_offers,
        SupportOffer(
            offer_id="offer-a-review",
            expert_person_id="p-a",
            skill_ids=(AI_DESIGN,),
            support_type=SupportType.REVIEW,
            max_hours_per_week=3,
            revoked=revoked,
        ),
    )
    requests = (
        ()
        if status is None
        else (
            SupportRequest(
                request_id="req-1",
                offer_id="offer-a-review",
                role_id="role-ai-design",
                hours_per_week=2,
                acceptance_status=status,
            ),
        )
    )
    preferences = (
        DEMO.preferences
        if with_pref
        else tuple(p for p in DEMO.preferences if p.person_id != "p-c")
    )
    return replace(DEMO, support_offers=offers, support_requests=requests, preferences=preferences)


def growth() -> TeamProposal:
    return proposal(
        ("role-customer", "p-a"),
        ("role-ai-design", "p-c"),
        ("role-requirements", "p-b"),
        ("role-qa", "p-d"),
        stretch=("role-ai-design",),
        confirm=False,
    ).model_copy(
        update={
            "confirmations": (
                RuleConfirmation(role_id="role-ai-design", rule_index=0, person_id="p-c"),
            )
        }
    )


def test_stretch_with_accepted_expert_is_supported() -> None:
    evaluation = evaluate(stretch_dataset(AcceptanceStatus.ACCEPTED), growth(), AS_OF)
    skill = result(evaluation, f"skill:role-ai-design:{AI_DESIGN}")
    assert skill.status is ConstraintStatus.PASSED
    assert result(evaluation, "reviewer:task-design-review").status is ConstraintStatus.PASSED
    ai_cov = next(c for c in evaluation.coverage if c.role_id == "role-ai-design")
    assert ai_cov.skills[0].status is SkillCoverageStatus.SUPPORTED_STRETCH
    assert evaluation.confirmed_support_hours_by_role["role-ai-design"] == 2.0


def test_stretch_with_pending_expert_does_not_count_hours() -> None:
    """AT-11: an unaccepted Expert is shown as needing acceptance and adds no confirmed hours."""
    evaluation = evaluate(stretch_dataset(AcceptanceStatus.PENDING), growth(), AS_OF)
    skill = result(evaluation, f"skill:role-ai-design:{AI_DESIGN}")
    assert skill.status is ConstraintStatus.PENDING_CONFIRMATION
    assert skill.reason_code is ReasonCode.SUPPORT_ACCEPTANCE_PENDING
    assert evaluation.confirmed_support_hours_by_role["role-ai-design"] == 0
    assert not evaluation.is_executable


@pytest.mark.parametrize(
    ("dataset", "reason"),
    [
        (stretch_dataset(None), ReasonCode.MENTOR_UNAVAILABLE),
        (stretch_dataset(AcceptanceStatus.DECLINED), ReasonCode.MENTOR_UNAVAILABLE),
        (
            stretch_dataset(AcceptanceStatus.ACCEPTED, revoked=True),
            ReasonCode.NETWORK_ACCESS_DENIED,
        ),
    ],
)
def test_stretch_without_usable_support_fails_with_reason(
    dataset: TsteDataset, reason: ReasonCode
) -> None:
    evaluation = evaluate(dataset, growth(), AS_OF)
    skill = result(evaluation, f"skill:role-ai-design:{AI_DESIGN}")
    assert skill.status is ConstraintStatus.FAILED
    assert skill.reason_code is reason
    assert evaluation.confirmed_support_hours_by_role["role-ai-design"] == 0


def test_stretch_requires_the_persons_own_disclosure() -> None:
    """Without a disclosed Stretch wish the stretch path is unavailable; plain rules apply."""
    dataset = stretch_dataset(AcceptanceStatus.ACCEPTED, with_pref=False)
    evaluation = evaluate(dataset, growth(), AS_OF)
    skill = result(evaluation, f"skill:role-ai-design:{AI_DESIGN}")
    assert skill.status is ConstraintStatus.FAILED
    assert skill.reason_code is ReasonCode.INSUFFICIENT_EVIDENCE


def test_stretch_on_role_that_disallows_it_uses_plain_rules() -> None:
    qa_stretch = proposal(("role-qa", "p-e"), stretch=("role-qa",), confirm=False)
    evaluation = evaluate(DEMO, qa_stretch, AS_OF)
    assert (
        result(evaluation, "skill:role-qa:ROL-QA").status is ConstraintStatus.PENDING_CONFIRMATION
    )


def test_reviewer_without_authority_fails() -> None:
    junior_design = proposal(("role-ai-design", "p-c"), confirm=False)
    evaluation = evaluate(DEMO, junior_design, AS_OF)
    review = result(evaluation, "reviewer:task-design-review")
    assert review.status is ConstraintStatus.FAILED
    assert review.reason_code is ReasonCode.MENTOR_UNAVAILABLE


def test_every_non_passed_result_with_a_reason_offers_remedies() -> None:
    """FR-041: unfulfilled conditions come with safe alternatives."""
    evaluation = evaluate(DEMO, proposal(("role-ai-design", "p-c")), AS_OF)
    assert evaluation.failures
    for r in evaluation.results:
        if r.status is not ConstraintStatus.PASSED:
            assert r.reason_code is not None
            assert r.remedies
        else:
            assert r.reason_code is None


def test_reason_catalog_covers_every_code() -> None:
    assert set(REASON_CATALOG) == set(ReasonCode)
    assert all(info.safe_alternatives for info in REASON_CATALOG.values())


def test_evaluation_is_deterministic() -> None:
    assert evaluate(DEMO, ok_proposal(), AS_OF) == evaluate(DEMO, ok_proposal(), AS_OF)


def test_proposal_validation() -> None:
    with pytest.raises(ValueError, match="only one assignee"):
        proposal(("role-qa", "p-c"), ("role-qa", "p-d"))
    with pytest.raises(ValueError, match="unknown person_id"):
        evaluate(DEMO, proposal(("role-qa", "ghost")), AS_OF)
    with pytest.raises(ValueError, match="unknown role_id"):
        evaluate(DEMO, proposal(("role-ghost", "p-a")), AS_OF)


def test_no_failure_is_ever_offset_by_anything_else() -> None:
    """HC-T4 invariant over random proposals: feasibility is derived from statuses only."""
    extended = build_extended_demo()
    roles = tuple(r.model_copy(update={"is_critical": False}) for r in extended.roles)
    dataset = replace(extended, roles=roles)
    rng = random.Random(20261109)
    people = [p.person_id for p in dataset.persons]
    saw_failure = saw_non_failure = executable = False
    for _ in range(300):
        picked = rng.sample(dataset.roles, k=rng.randint(0, 3))
        candidate = TeamProposal(
            assignments=tuple(
                Assignment(role_id=r.role_id, person_id=rng.choice(people)) for r in picked
            )
        )
        evaluation = evaluate(dataset, candidate, date(2026, 11, 9))
        if evaluation.failures:
            saw_failure = True
            assert evaluation.feasibility is Feasibility.INFEASIBLE
            assert not evaluation.is_executable
        else:
            saw_non_failure = True
        if evaluation.is_executable:
            executable = True
            assert evaluation.counts.failed == 0
            assert evaluation.counts.pending_confirmation == 0
            assert evaluation.counts.requires_approval == 0
            assert not evaluation.unfilled_critical_role_ids
        assert evaluation.counts.failed == len(evaluation.failures)
    assert saw_failure and saw_non_failure and executable
