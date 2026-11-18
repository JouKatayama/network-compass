from enum import StrEnum


class JudgmentLevel(StrEnum):
    """A proposed class of judgment from a synthetic policy. Not an Accenture authority scheme."""

    L1 = "l1"  # self-service, within an approved policy
    L2 = "l2"  # peer review
    L3 = "l3"  # lead decision
    L4 = "l4"  # formal approval elsewhere; this tool only points to it


class JudgmentStatus(StrEnum):
    """Every outcome is a record. None of them is a formal approval (ADR-018, HC-T5)."""

    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    NEEDS_INFORMATION = "needs_information"
    ESCALATION_REQUESTED = "escalation_requested"
    AGREED_ON_RECORD = "agreed_on_record"
    DECLINED_ON_RECORD = "declined_on_record"
    WITHDRAWN = "withdrawn"
    CANCELLED = "cancelled"


OPEN_STATUSES = frozenset(
    {
        JudgmentStatus.PENDING_REVIEW,
        JudgmentStatus.NEEDS_INFORMATION,
        JudgmentStatus.ESCALATION_REQUESTED,
    }
)

REVIEWABLE_STATUSES = frozenset(
    {JudgmentStatus.PENDING_REVIEW, JudgmentStatus.ESCALATION_REQUESTED}
)


class RiskFlag(StrEnum):
    """Conditions that always send a judgment to the formal route, whatever any rule says."""

    CONTRACT = "contract"
    BUDGET = "budget"
    PERSONNEL = "personnel"
    PERSONAL_DATA = "personal_data"
    SECURITY = "security"


class ClassificationState(StrEnum):
    CLASSIFIED = "classified"
    NEEDS_POLICY_REVIEW = "needs_policy_review"


class ReasonCode(StrEnum):
    POLICY_UNDEFINED = "policy_undefined"
    POLICY_CONFLICT = "policy_conflict"
    AUTHORITY_NOT_FOUND = "authority_not_found"
    DUE_DATE_PASSED = "due_date_passed"
    SECURITY_OR_CONTRACT_GATE = "security_or_contract_gate"
    REQUEST_REVISED = "request_revised"
    ACTOR_NOT_PERMITTED = "actor_not_permitted"
    INVALID_TRANSITION = "invalid_transition"


class EventType(StrEnum):
    SUBMIT = "submit"
    REQUEST_INFORMATION = "request_information"
    RESUBMIT = "resubmit"
    ESCALATE = "escalate"
    RECORD_AGREEMENT = "record_agreement"
    RECORD_DECLINE = "record_decline"
    WITHDRAW = "withdraw"
    CANCEL = "cancel"
