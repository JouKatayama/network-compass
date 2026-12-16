"""Roles, permissions and audit events for TCI. Pure and deterministic.

The identity behind a role is still a demo-grade claim (DR-06, ADR-016). Permission to ask is not
permission to see: what a member can see is decided on the data, from the project they belong to.
Administrators see the trail of what was done and nothing else.
"""

from enum import StrEnum
from typing import Annotated

from pydantic import AwareDatetime, StringConstraints

from app.tci.domain.base import Identifier, TciModel

ActorId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.:@\-]{1,64}$")]
AuditDetail = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_:.\-]{1,80}$")]


class TciRole(StrEnum):
    MEMBER = "member"
    ADMIN = "admin"


class TciAction(StrEnum):
    VIEW_PROJECTS = "view_projects"
    VIEW_BRIEF = "view_brief"
    VIEW_RECOMMENDATIONS = "view_recommendations"
    VIEW_EXPLANATION = "view_explanation"
    SUBMIT_FEEDBACK = "submit_feedback"
    VIEW_FEEDBACK = "view_feedback"
    VIEW_SETTINGS = "view_settings"
    EDIT_SETTINGS = "edit_settings"
    VIEW_ONBOARDING = "view_onboarding"
    EDIT_ONBOARDING = "edit_onboarding"
    VIEW_ASSETS = "view_assets"
    VIEW_AUDIT = "view_audit"


_OWN_CONTEXT = frozenset(
    {
        TciAction.VIEW_PROJECTS,
        TciAction.VIEW_BRIEF,
        TciAction.VIEW_RECOMMENDATIONS,
        TciAction.VIEW_EXPLANATION,
        TciAction.SUBMIT_FEEDBACK,
        TciAction.VIEW_FEEDBACK,
        TciAction.VIEW_SETTINGS,
        TciAction.EDIT_SETTINGS,
        TciAction.VIEW_ONBOARDING,
        TciAction.EDIT_ONBOARDING,
        TciAction.VIEW_ASSETS,
    }
)

PERMISSIONS: dict[TciRole, frozenset[TciAction]] = {
    TciRole.MEMBER: _OWN_CONTEXT,
    TciRole.ADMIN: frozenset({TciAction.VIEW_AUDIT}),
}


def is_allowed(role: TciRole, action: TciAction) -> bool:
    return action in PERMISSIONS[role]


class Actor(TciModel):
    role: TciRole
    actor_id: ActorId


class AuditOutcome(StrEnum):
    ALLOWED = "allowed"
    DENIED = "denied"


class TciAuditEvent(TciModel):
    """Structured codes only. The audit trail never stores what a person was shown."""

    event_id: Identifier
    occurred_at: AwareDatetime
    actor_role: TciRole
    actor_id: ActorId
    action: TciAction
    outcome: AuditOutcome
    target_id: Identifier | None = None
    detail: AuditDetail | None = None
