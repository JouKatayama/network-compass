"""A read-only view of the judgment policy and of who may review in someone's place (UI-21).

Nothing here can change a rule or a delegation: the policy and the ledger are the source of truth
(synthetic for now) and this only shows them. A rule that is missing or conflicting is shown as
needing a review, never as the lowest level. The formal route (L4) is shown as not delegable.
"""

from datetime import date, datetime
from enum import StrEnum

from pydantic import AwareDatetime

from app.dfi.application.views import DISCLAIMER
from app.dfi.domain.base import DfiModel, Identifier, Text
from app.dfi.domain.delegation import Delegation
from app.dfi.domain.enums import JudgmentLevel, RiskFlag
from app.dfi.domain.policy import PolicyRule, PolicySet
from app.dfi.domain.policy_copy import CopySource

UNCONFIRMED = "情報未確認"


class RuleStanding(StrEnum):
    IN_FORCE = "in_force"
    NOT_YET = "not_yet"
    ENDED = "ended"


class RuleView(DfiModel):
    rule_id: Identifier
    decision_type: Identifier
    level: JudgmentLevel
    owner_role: Identifier | None
    escalation_owner_role: Identifier | None
    confirm_conditions: tuple[Text, ...]
    valid_from: date
    valid_until: date | None
    standing: RuleStanding
    delegable: bool


class FormalRouteView(DfiModel):
    rule_id: Identifier
    level: JudgmentLevel
    delegable: bool
    triggers: tuple[RiskFlag, ...]


class PolicyView(DfiModel):
    policy_version: Identifier
    as_of: date
    rules: tuple[RuleView, ...]
    formal_route: FormalRouteView
    needs_review: tuple[Identifier, ...]  # decision types whose in-force rules disagree
    source: CopySource  # where this read-only copy came from
    note: str
    data_class: str = "synthetic"
    mode: str = "shadow"
    disclaimer: str = DISCLAIMER


class DelegationStanding(StrEnum):
    ACTIVE = "active"
    NOT_STARTED = "not_started"
    ENDED = "ended"
    REVOKED = "revoked"


class DelegationView(DfiModel):
    delegation_id: Identifier
    delegator_role: Identifier
    delegate_ref: Identifier
    project_ref: Identifier
    max_level: JudgmentLevel
    valid_from: AwareDatetime
    valid_until: AwareDatetime
    basis: Text
    standing: DelegationStanding


class DelegationList(DfiModel):
    delegations: tuple[DelegationView, ...]
    as_of: AwareDatetime
    source: CopySource
    note: str
    data_class: str = "synthetic"
    mode: str = "shadow"
    disclaimer: str = DISCLAIMER


POLICY_NOTE = (
    "ここに無い判断の種類は「要確認」になり、いちばん低い段階とは読みません。"
    "リスクの印が 1 つでもあれば、規則にかかわらず L4（正式な承認の導線）です。"
    "この画面は規則を見せるだけで、変更はできません。"
    "規則の正本は、組織の記録です。ここにあるのは、その写しです。"
)
DELEGATION_NOTE = (
    "委任は、台帳に記録があるときだけ成り立ちます。立場が上であること、同僚であることは、"
    "委任になりません。L4 は委任できません。本人の確認なしに、代わりの人を決めることもしません。"
)


def _standing(rule: PolicyRule, on: date) -> RuleStanding:
    if on < rule.valid_from:
        return RuleStanding.NOT_YET
    if rule.valid_until is not None and on > rule.valid_until:
        return RuleStanding.ENDED
    return RuleStanding.IN_FORCE


def policy_view(policy: PolicySet, on: date, source: CopySource) -> PolicyView:
    rules = tuple(
        RuleView(
            rule_id=r.rule_id,
            decision_type=r.decision_type,
            level=r.level,
            owner_role=r.owner_role,
            escalation_owner_role=r.escalation_owner_role,
            confirm_conditions=r.confirm_conditions,
            valid_from=r.valid_from,
            valid_until=r.valid_until,
            standing=_standing(r, on),
            delegable=r.level is not JudgmentLevel.L4,
        )
        for r in sorted(policy.rules, key=lambda r: (r.level.value, r.rule_id))
    )
    by_type: dict[str, set[tuple[object, object, object]]] = {}
    for r in policy.rules:
        if _standing(r, on) is RuleStanding.IN_FORCE:
            by_type.setdefault(r.decision_type, set()).add(
                (r.level, r.owner_role, r.escalation_owner_role)
            )
    return PolicyView(
        policy_version=policy.version,
        as_of=on,
        rules=rules,
        formal_route=FormalRouteView(
            rule_id=policy.formal_gate_rule_id,
            level=JudgmentLevel.L4,
            delegable=False,
            triggers=tuple(RiskFlag),
        ),
        needs_review=tuple(sorted(t for t, kinds in by_type.items() if len(kinds) > 1)),
        source=source,
        note=POLICY_NOTE,
    )


def _delegation_standing(d: Delegation, now: datetime) -> DelegationStanding:
    if d.revoked:
        return DelegationStanding.REVOKED
    if now < d.valid_from:
        return DelegationStanding.NOT_STARTED
    if now >= d.valid_until:
        return DelegationStanding.ENDED
    return DelegationStanding.ACTIVE


def delegation_list(
    delegations: tuple[Delegation, ...], now: AwareDatetime, source: CopySource
) -> DelegationList:
    return DelegationList(
        delegations=tuple(
            DelegationView(
                delegation_id=d.delegation_id,
                delegator_role=d.delegator_role,
                delegate_ref=d.delegate_ref,
                project_ref=d.project_ref,
                max_level=d.max_level,
                valid_from=d.valid_from,
                valid_until=d.valid_until,
                basis=d.basis,
                standing=_delegation_standing(d, now),
            )
            for d in sorted(delegations, key=lambda d: d.delegation_id)
        ),
        as_of=now,
        source=source,
        note=DELEGATION_NOTE,
    )
