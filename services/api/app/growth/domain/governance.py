"""Roles, permissions and audit events for the Growth Studio. Pure and deterministic.

A Growth Studio profile is the member's own. No role but the member's own can read, write, export
or delete it: not a lead, not a sponsor, not an administrator. Administrators see the trail of
what was done (who, which kind of action, allowed or denied) and nothing else. The trail never holds
what anyone wrote.
"""

from enum import StrEnum
from typing import Annotated

from pydantic import AwareDatetime, StringConstraints

from app.growth.domain.base import GrowthModel, Identifier

ActorId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.:@\-]{1,64}$")]
AuditDetail = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_:.\-]{1,80}$")]


class GrowthRole(StrEnum):
    MEMBER = "member"
    ADMIN = "admin"


class GrowthAction(StrEnum):
    VIEW_OWN = "view_own"
    WRITE_OWN = "write_own"
    EXPORT_OWN = "export_own"
    DELETE_OWN = "delete_own"
    VIEW_AUDIT = "view_audit"


_OWN = frozenset(
    {
        GrowthAction.VIEW_OWN,
        GrowthAction.WRITE_OWN,
        GrowthAction.EXPORT_OWN,
        GrowthAction.DELETE_OWN,
    }
)

PERMISSIONS: dict[GrowthRole, frozenset[GrowthAction]] = {
    GrowthRole.MEMBER: _OWN,
    GrowthRole.ADMIN: frozenset({GrowthAction.VIEW_AUDIT}),
}


def is_allowed(role: GrowthRole, action: GrowthAction) -> bool:
    return action in PERMISSIONS[role]


class Actor(GrowthModel):
    role: GrowthRole
    actor_id: ActorId


class AuditOutcome(StrEnum):
    ALLOWED = "allowed"
    DENIED = "denied"


class GrowthAuditEvent(GrowthModel):
    """Structured codes only. The audit trail never stores what a person wrote or read."""

    event_id: Identifier
    occurred_at: AwareDatetime
    actor_role: GrowthRole
    actor_id: ActorId
    action: GrowthAction
    outcome: AuditOutcome
    target_id: Identifier | None = None
    detail: AuditDetail | None = None
