from datetime import date

import pytest
from pydantic import ValidationError

from app.dfi.domain.enums import ClassificationState, JudgmentLevel, ReasonCode, RiskFlag
from app.dfi.domain.fixtures import SYNTHETIC_POLICY_V1
from app.dfi.domain.policy import PolicyRule, PolicySet, classify

ON = date(2026, 11, 17)


def level_of(decision_type: str, flags: tuple[RiskFlag, ...] = ()) -> JudgmentLevel | None:
    return classify(
        decision_type=decision_type, risk_flags=flags, policy=SYNTHETIC_POLICY_V1, on=ON
    ).proposed_level


def rule(rule_id: str, **changes: object) -> PolicyRule:
    base: dict[str, object] = {
        "rule_id": rule_id,
        "decision_type": "x",
        "level": JudgmentLevel.L3,
        "owner_role": "pl",
        "valid_from": date(2026, 1, 1),
    }
    return PolicyRule.model_validate({**base, **changes})


def policy(*rules: PolicyRule) -> PolicySet:
    return PolicySet(version="p-1", rules=rules, formal_gate_rule_id="gate")


def test_the_same_input_and_policy_version_give_the_same_classification() -> None:
    results = [
        classify(
            decision_type="verification_scope_change",
            risk_flags=(),
            policy=SYNTHETIC_POLICY_V1,
            on=ON,
        )
        for _ in range(3)
    ]
    assert results[0] == results[1] == results[2]
    assert results[0].policy_version == "dfi-policy-v1"
    assert results[0].policy_rule_id == "synthetic-policy-l3-01"


@pytest.mark.parametrize(
    ("decision_type", "level"),
    [
        ("internal_doc_structure", JudgmentLevel.L1),
        ("peer_design_review", JudgmentLevel.L2),
        ("verification_scope_change", JudgmentLevel.L3),
        ("priority_change", JudgmentLevel.L3),
    ],
)
def test_each_registered_judgment_gets_the_level_of_its_rule(
    decision_type: str, level: JudgmentLevel
) -> None:
    assert level_of(decision_type) is level


def test_an_unregistered_judgment_needs_policy_review_and_is_never_level_one() -> None:
    result = classify(
        decision_type="something_new", risk_flags=(), policy=SYNTHETIC_POLICY_V1, on=ON
    )
    assert result.state is ClassificationState.NEEDS_POLICY_REVIEW
    assert result.proposed_level is None
    assert result.policy_rule_id is None
    assert result.reason_codes == (ReasonCode.POLICY_UNDEFINED,)


def test_two_rules_that_disagree_decide_nothing() -> None:
    both = policy(rule("a", level=JudgmentLevel.L2), rule("b", level=JudgmentLevel.L3))
    result = classify(decision_type="x", risk_flags=(), policy=both, on=ON)
    assert result.state is ClassificationState.NEEDS_POLICY_REVIEW
    assert result.proposed_level is None
    assert result.reason_codes == (ReasonCode.POLICY_CONFLICT,)


def test_two_rules_that_differ_only_in_owner_also_conflict() -> None:
    both = policy(rule("a", owner_role="pl"), rule("b", owner_role="sponsor"))
    result = classify(decision_type="x", risk_flags=(), policy=both, on=ON)
    assert result.reason_codes == (ReasonCode.POLICY_CONFLICT,)


def test_two_rules_that_agree_are_not_a_conflict_and_the_first_id_is_cited() -> None:
    both = policy(rule("b"), rule("a"))
    result = classify(decision_type="x", risk_flags=(), policy=both, on=ON)
    assert result.state is ClassificationState.CLASSIFIED
    assert result.policy_rule_id == "a"


def test_a_rule_outside_its_validity_does_not_apply() -> None:
    limited = policy(rule("a", valid_from=date(2026, 6, 1), valid_until=date(2026, 6, 30)))
    for day in (date(2026, 5, 31), date(2026, 7, 1)):
        result = classify(decision_type="x", risk_flags=(), policy=limited, on=day)
        assert result.reason_codes == (ReasonCode.POLICY_UNDEFINED,)
    for day in (date(2026, 6, 1), date(2026, 6, 30)):
        assert classify(decision_type="x", risk_flags=(), policy=limited, on=day).proposed_level


@pytest.mark.parametrize("flag", list(RiskFlag))
def test_any_risk_flag_goes_to_the_formal_route_even_when_a_lower_rule_exists(
    flag: RiskFlag,
) -> None:
    result = classify(
        decision_type="internal_doc_structure",
        risk_flags=(flag,),
        policy=SYNTHETIC_POLICY_V1,
        on=ON,
    )
    assert result.proposed_level is JudgmentLevel.L4
    assert result.policy_rule_id == "synthetic-gate-l4"
    assert result.reason_codes == (ReasonCode.SECURITY_OR_CONTRACT_GATE,)
    assert result.owner_role is None
    assert result.escalation_owner_role is None


def test_a_risk_flag_beats_an_unregistered_judgment_too() -> None:
    assert level_of("something_new", (RiskFlag.BUDGET,)) is JudgmentLevel.L4


def test_conditions_still_to_confirm_are_carried_and_level_one_needs_no_review() -> None:
    l3 = classify(
        decision_type="verification_scope_change", risk_flags=(), policy=SYNTHETIC_POLICY_V1, on=ON
    )
    assert l3.unresolved_conditions == ("利用条件を確認すること",)
    assert l3.review_required is True
    assert l3.escalation_owner_role == "sponsor"
    l1 = classify(
        decision_type="internal_doc_structure", risk_flags=(), policy=SYNTHETIC_POLICY_V1, on=ON
    )
    assert l1.review_required is False
    assert classify(
        decision_type="peer_design_review", risk_flags=(), policy=SYNTHETIC_POLICY_V1, on=ON
    ).review_required


@pytest.mark.parametrize(
    "bad",
    [
        {"level": JudgmentLevel.L4, "owner_role": "pl"},
        {"level": JudgmentLevel.L2, "owner_role": None},
        {"valid_until": date(2025, 12, 31)},
    ],
)
def test_a_rule_that_contradicts_itself_is_refused(bad: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        rule("a", **bad)


def test_a_policy_refuses_duplicate_ids_and_a_gate_that_is_also_a_rule() -> None:
    with pytest.raises(ValidationError):
        policy(rule("a"), rule("a", decision_type="y"))
    with pytest.raises(ValidationError):
        PolicySet(version="p", rules=(rule("a"),), formal_gate_rule_id="a")
