"""Roles, permissions and audit events for DFI. Pure and deterministic.

The identity behind a role is still a demo-grade claim (DR-06, ADR-016); this module only says
what each role may do once an identity is accepted. Permission to act is not permission to see:
which requests a person can see is decided on the data, in the service.
"""

from enum import StrEnum
from typing import Annotated

from pydantic import AwareDatetime, StringConstraints

from app.dfi.domain.base import DfiModel, Identifier

ActorId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.:@\-]{1,64}$")]
AuditDetail = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_:.\-]{1,80}$")]


class DfiRole(StrEnum):
    MEMBER = "member"
    PL = "pl"
    PEER_REVIEWER = "peer_reviewer"
    SPONSOR = "sponsor"
    ADMIN = "admin"


class DfiAction(StrEnum):
    CREATE_REQUEST = "create_request"
    VIEW_REQUEST = "view_request"
    EDIT_OWN_REQUEST = "edit_own_request"
    REVIEW_REQUEST = "review_request"
    VIEW_AUDIT = "view_audit"
    VIEW_ANALYSIS = "view_analysis"
    VIEW_POLICY = "view_policy"
    VIEW_DELEGATIONS = "view_delegations"
    PLAN_TASK = "plan_task"


# Everyone who can use the tool may read the rules (they say who judges what). Who may stand in for
# whom is shown to those who review, not to every member.
_OWN_WORK = frozenset(
    {
        DfiAction.CREATE_REQUEST,
        DfiAction.VIEW_REQUEST,
        DfiAction.EDIT_OWN_REQUEST,
        DfiAction.VIEW_POLICY,
    }
)
_REVIEWING = _OWN_WORK | {DfiAction.REVIEW_REQUEST, DfiAction.VIEW_DELEGATIONS}

# Least privilege. Administrators see the trail of what was done, never the requests themselves.
PERMISSIONS: dict[DfiRole, frozenset[DfiAction]] = {
    DfiRole.MEMBER: _OWN_WORK,
    # Only the PL says what a task depends on, needs and by when.
    DfiRole.PL: _REVIEWING | {DfiAction.VIEW_ANALYSIS, DfiAction.PLAN_TASK},
    DfiRole.PEER_REVIEWER: _REVIEWING,
    DfiRole.SPONSOR: _REVIEWING | {DfiAction.VIEW_ANALYSIS},
    DfiRole.ADMIN: frozenset({DfiAction.VIEW_AUDIT}),
}


def is_allowed(role: DfiRole, action: DfiAction) -> bool:
    return action in PERMISSIONS[role]


class Actor(DfiModel):
    role: DfiRole
    actor_id: ActorId


class AuditOutcome(StrEnum):
    ALLOWED = "allowed"
    DENIED = "denied"


class DfiAuditEvent(DfiModel):
    """Structured codes only. The audit trail never stores what a person wrote."""

    event_id: Identifier
    occurred_at: AwareDatetime
    actor_role: DfiRole
    actor_id: ActorId
    action: DfiAction
    outcome: AuditOutcome
    target_id: Identifier | None = None
    detail: AuditDetail | None = None
