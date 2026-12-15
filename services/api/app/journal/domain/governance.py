"""Roles, permissions and audit events for the Learning Journal. Pure and deterministic.

A journal is the member's own. No role but the member's own can read, write, export or delete it:
not a lead, not a sponsor, not an administrator. Administrators see the trail of what was done
(who, which kind of action, allowed or denied) and nothing else. The trail never holds what
anyone wrote.
"""

from enum import StrEnum
from typing import Annotated

from pydantic import AwareDatetime, StringConstraints

from app.journal.domain.base import Identifier, JournalModel

ActorId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.:@\-]{1,64}$")]
AuditDetail = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_:.\-]{1,80}$")]


class JournalRole(StrEnum):
    MEMBER = "member"
    ADMIN = "admin"


class JournalAction(StrEnum):
    VIEW_OWN = "view_own"
    WRITE_OWN = "write_own"
    EXPORT_OWN = "export_own"
    DELETE_OWN = "delete_own"
    VIEW_AUDIT = "view_audit"


_OWN = frozenset(
    {
        JournalAction.VIEW_OWN,
        JournalAction.WRITE_OWN,
        JournalAction.EXPORT_OWN,
        JournalAction.DELETE_OWN,
    }
)

PERMISSIONS: dict[JournalRole, frozenset[JournalAction]] = {
    JournalRole.MEMBER: _OWN,
    JournalRole.ADMIN: frozenset({JournalAction.VIEW_AUDIT}),
}


def is_allowed(role: JournalRole, action: JournalAction) -> bool:
    return action in PERMISSIONS[role]


class Actor(JournalModel):
    role: JournalRole
    actor_id: ActorId


class AuditOutcome(StrEnum):
    ALLOWED = "allowed"
    DENIED = "denied"


class JournalAuditEvent(JournalModel):
    """Structured codes only. The audit trail never stores what a person wrote or read."""

    event_id: Identifier
    occurred_at: AwareDatetime
    actor_role: JournalRole
    actor_id: ActorId
    action: JournalAction
    outcome: AuditOutcome
    target_id: Identifier | None = None
    detail: AuditDetail | None = None
