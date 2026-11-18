"""Which class of judgment a request is, from a versioned policy (DFI-FR-002/003, ADR-018 §3).

The result is a candidate for a person to confirm. An unknown or conflicting policy is never
read as the lowest level.
"""

from datetime import date
from typing import Self

from pydantic import model_validator

from app.dfi.domain.base import DfiModel, Identifier, Text
from app.dfi.domain.enums import ClassificationState, JudgmentLevel, ReasonCode, RiskFlag


class PolicyRule(DfiModel):
    rule_id: Identifier
    decision_type: Identifier
    level: JudgmentLevel
    owner_role: Identifier | None = None
    escalation_owner_role: Identifier | None = None
    confirm_conditions: tuple[Text, ...] = ()
    valid_from: date
    valid_until: date | None = None

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.valid_until is not None and self.valid_until < self.valid_from:
            raise ValueError(f"{self.rule_id}: valid_until must not be before valid_from")
        if self.level is JudgmentLevel.L4 and self.owner_role is not None:
            raise ValueError(f"{self.rule_id}: a formal approval has no owner in this tool")
        if self.level is not JudgmentLevel.L4 and self.owner_role is None:
            raise ValueError(f"{self.rule_id}: levels 1-3 need an owner role")
        return self

    def applies(self, decision_type: str, on: date) -> bool:
        return (
            self.decision_type == decision_type
            and self.valid_from <= on
            and (self.valid_until is None or on <= self.valid_until)
        )


class PolicySet(DfiModel):
    version: Identifier
    rules: tuple[PolicyRule, ...]
    formal_gate_rule_id: Identifier

    @model_validator(mode="after")
    def _unique_ids(self) -> Self:
        ids = [r.rule_id for r in self.rules]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate rule_id")
        if self.formal_gate_rule_id in ids:
            raise ValueError("the formal gate is not an ordinary rule")
        return self


class Classification(DfiModel):
    state: ClassificationState
    policy_version: Identifier
    proposed_level: JudgmentLevel | None = None
    policy_rule_id: Identifier | None = None
    owner_role: Identifier | None = None
    escalation_owner_role: Identifier | None = None
    review_required: bool = True
    reason_codes: tuple[ReasonCode, ...] = ()
    unresolved_conditions: tuple[Text, ...] = ()


def classify(
    *,
    decision_type: str,
    risk_flags: tuple[RiskFlag, ...],
    policy: PolicySet,
    on: date,
) -> Classification:
    # The stricter rule wins: a risk flag goes to the formal route whatever the rules say.
    if risk_flags:
        return Classification(
            state=ClassificationState.CLASSIFIED,
            policy_version=policy.version,
            proposed_level=JudgmentLevel.L4,
            policy_rule_id=policy.formal_gate_rule_id,
            reason_codes=(ReasonCode.SECURITY_OR_CONTRACT_GATE,),
        )

    matching = sorted(
        (r for r in policy.rules if r.applies(decision_type, on)), key=lambda r: r.rule_id
    )
    if not matching:
        return Classification(
            state=ClassificationState.NEEDS_POLICY_REVIEW,
            policy_version=policy.version,
            reason_codes=(ReasonCode.POLICY_UNDEFINED,),
        )
    if len({(r.level, r.owner_role, r.escalation_owner_role) for r in matching}) > 1:
        return Classification(
            state=ClassificationState.NEEDS_POLICY_REVIEW,
            policy_version=policy.version,
            reason_codes=(ReasonCode.POLICY_CONFLICT,),
        )

    rule = matching[0]
    return Classification(
        state=ClassificationState.CLASSIFIED,
        policy_version=policy.version,
        proposed_level=rule.level,
        policy_rule_id=rule.rule_id,
        owner_role=rule.owner_role,
        escalation_owner_role=rule.escalation_owner_role,
        review_required=rule.level is not JudgmentLevel.L1,
        unresolved_conditions=rule.confirm_conditions,
    )
