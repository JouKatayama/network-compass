"""Delegation: a recorded, bounded permission to review in someone's place (S2). Pure.

A delegation exists only because a ledger says so. Being senior to someone, or a colleague of
someone, never makes anybody a delegate. The ledger here is synthetic; the real source of truth
(OQ-DFI-02) is not decided. A delegation can never cover the formal-approval route (L4).
"""

from pydantic import AwareDatetime, field_validator

from app.dfi.domain.base import DfiModel, Identifier, Text
from app.dfi.domain.enums import JudgmentLevel

_ORDER = {JudgmentLevel.L1: 1, JudgmentLevel.L2: 2, JudgmentLevel.L3: 3}


class Delegation(DfiModel):
    delegation_id: Identifier
    delegator_role: Identifier  # the owner role whose reviews may be done by the delegate
    delegate_ref: Identifier
    project_ref: Identifier
    max_level: JudgmentLevel
    valid_from: AwareDatetime
    valid_until: AwareDatetime
    basis: Text  # why this delegation exists (synthetic text; never copied into an event)
    revoked: bool = False

    @field_validator("max_level")
    @classmethod
    def _never_the_formal_route(cls, level: JudgmentLevel) -> JudgmentLevel:
        if level not in _ORDER:
            raise ValueError("a delegation cannot cover the formal approval route")
        return level

    @field_validator("valid_until")
    @classmethod
    def _window_is_forward(cls, until: AwareDatetime, info: object) -> AwareDatetime:
        start = getattr(info, "data", {}).get("valid_from")
        if start is not None and until <= start:
            raise ValueError("a delegation must end after it starts")
        return until


def delegation_applies(
    delegation: Delegation,
    *,
    reviewer_ref: str,
    requester_ref: str,
    project_ref: str,
    level: JudgmentLevel | None,
    owning_roles: frozenset[str],
    now: AwareDatetime,
) -> bool:
    """True only when every condition holds. Any missing piece means no."""
    if level is None or level not in _ORDER:
        return False
    return (
        not delegation.revoked
        and delegation.delegate_ref == reviewer_ref
        and reviewer_ref != requester_ref
        and delegation.project_ref == project_ref
        and delegation.delegator_role in owning_roles
        and _ORDER[level] <= _ORDER[delegation.max_level]
        and delegation.valid_from <= now < delegation.valid_until
    )
