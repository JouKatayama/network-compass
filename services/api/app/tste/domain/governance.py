"""Roles, permissions and audit events (FR-054/056, HC-T5/T7). Pure and deterministic."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import StringConstraints

from app.tste.domain.base import TsteModel
from app.tste.domain.models import Identifier

# Comes from a request header and is stored, so only a safe pseudonymous charset is accepted.
ActorId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.:@\-]{1,64}$")]


class TsteRole(StrEnum):
    PL = "pl"
    STAFFING = "staffing"
    MEMBER = "member"
    TNO_HR = "tno_hr"
    ADMIN = "admin"


class Action(StrEnum):
    VIEW_DATASETS = "view_datasets"
    VIEW_PROJECT = "view_project"
    EXPORT_DATA = "export_data"
    RUN_SCENARIOS = "run_scenarios"
    VIEW_RUN = "view_run"
    RECORD_DECISION = "record_decision"
    CONFIRM_DECISION = "confirm_decision"
    VIEW_DECISIONS = "view_decisions"
    VIEW_AUDIT = "view_audit"
    MANAGE_OWN_INPUTS = "manage_own_inputs"
    ANSWER_SUPPORT = "answer_support"
    REQUEST_SUPPORT = "request_support"
    VIEW_SUPPORT_REQUESTS = "view_support_requests"
    EDIT_ROLE_CARD = "edit_role_card"
    VIEW_KPI = "view_kpi"
    # ADR-024: read a review cycle (PL, Staffing); make a new version of one (PL only).
    VIEW_REVIEW_CYCLE = "view_review_cycle"
    MANAGE_REVIEW_CYCLE = "manage_review_cycle"
    # Only the offline command that loads the links writes this; no role can do it through the API.
    MANAGE_IDENTITY_LINKS = "manage_identity_links"


_DECIDERS = frozenset(
    {
        Action.VIEW_DATASETS,
        Action.VIEW_PROJECT,
        Action.EXPORT_DATA,
        Action.RUN_SCENARIOS,
        Action.VIEW_RUN,
        Action.RECORD_DECISION,
        Action.CONFIRM_DECISION,
        Action.VIEW_DECISIONS,
        Action.REQUEST_SUPPORT,
        Action.VIEW_SUPPORT_REQUESTS,
        Action.EDIT_ROLE_CARD,
        Action.VIEW_KPI,
        Action.VIEW_REVIEW_CYCLE,
    }
)

# Least privilege. Individual-level data (runs, decisions, exports) never reaches T&O/HR,
# admins or members; admins see the audit trail but not the people it is about.
# T&O/HR may see the aggregate overview (VIEW_KPI): counts and ranges, no person or run detail.
PERMISSIONS: dict[TsteRole, frozenset[Action]] = {
    TsteRole.PL: _DECIDERS | {Action.MANAGE_REVIEW_CYCLE},
    TsteRole.STAFFING: _DECIDERS,
    TsteRole.MEMBER: frozenset(
        {
            Action.VIEW_DATASETS,
            Action.CONFIRM_DECISION,
            Action.MANAGE_OWN_INPUTS,
            Action.ANSWER_SUPPORT,
        }
    ),
    TsteRole.TNO_HR: frozenset({Action.VIEW_DATASETS, Action.VIEW_PROJECT, Action.VIEW_KPI}),
    TsteRole.ADMIN: frozenset({Action.VIEW_DATASETS, Action.VIEW_AUDIT}),
}


def is_allowed(role: TsteRole, action: Action) -> bool:
    return action in PERMISSIONS[role]


class Actor(TsteModel):
    role: TsteRole
    actor_id: ActorId | None = None


class AuditOutcome(StrEnum):
    ALLOWED = "allowed"
    DENIED = "denied"


# Structured codes only: the audit trail never stores free text written by people.
AuditDetail = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_:.\-]{1,80}$")]


class AuditEvent(TsteModel):
    event_id: Identifier
    occurred_at: datetime
    actor_role: TsteRole
    actor_id: ActorId | None = None
    action: Action
    outcome: AuditOutcome
    run_id: Identifier | None = None
    target_id: Identifier | None = None
    detail: AuditDetail | None = None
