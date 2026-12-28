from enum import StrEnum


class EvidenceLevel(StrEnum):
    """Verification status of evidence for a role/task. Not a ranking of people."""

    UNKNOWN = "unknown"
    L1 = "L1"
    L2 = "L2"
    L3 = "L3"
    L4 = "L4"
    L5 = "L5"

    @property
    def ordinal(self) -> int | None:
        """1-5 for verified levels; None for UNKNOWN (never comparable to a level)."""
        return None if self is EvidenceLevel.UNKNOWN else int(self.value[1:])


class Severity(StrEnum):
    HARD = "hard"
    SOFT = "soft"


class Purpose(StrEnum):
    """Purpose limitation (HC-T6): data is usable only for a declared purpose."""

    SCENARIO_COMPARISON = "scenario_comparison"
    ROLE_MATCHING = "role_matching"
    GROWTH_SUPPORT = "growth_support"
    EXPERT_SUPPORT = "expert_support"
    # Giving a time slot for a review cycle (ADR-024 Q-6). Separate from scenario comparison, so
    # a permission given for one is never read as a permission for the other.
    REVIEW_COORDINATION = "review_coordination"


class AssetKind(StrEnum):
    AGENT = "agent"
    KNOWLEDGE = "knowledge"
    IP = "ip"
    TEMPLATE = "template"


class ReuseRights(StrEnum):
    """Whether an existing asset may be reused. Unknown is never read as permitted (HC-T4)."""

    PERMITTED = "permitted"
    REQUIRES_APPROVAL = "requires_approval"
    NOT_PERMITTED = "not_permitted"
    UNKNOWN = "unknown"


class AcceptanceStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    DECLINED = "declined"


class WorkMode(StrEnum):
    REMOTE = "remote"
    ONSITE = "onsite"
    HYBRID = "hybrid"


class CommunicationChannel(StrEnum):
    CHAT = "chat"
    MEETING = "meeting"
    IN_PERSON = "in_person"
    WRITTEN_SPEC = "written_spec"


class HardRuleType(StrEnum):
    CLIENT_ACCESS = "client_access"
    QUALIFICATION = "qualification"
    APPROVAL = "approval"
    CONFIDENTIALITY = "confidentiality"
    CONTRACT = "contract"


class HumanAiMode(StrEnum):
    HUMAN_ONLY = "human_only"
    HUMAN_WITH_AI = "human_with_ai"
    AI_WITH_HUMAN_REVIEW = "ai_with_human_review"


class SupportType(StrEnum):
    REVIEW = "review"
    MENTOR = "mentor"
    KNOWLEDGE_TRANSFER = "knowledge_transfer"


class CollaborationNeed(StrEnum):
    """Self-declared working conditions only. Never inferred (HC-T3)."""

    SYNC_MEETING_NEEDED = "sync_meeting_needed"
    WRITTEN_SPEC_PREFERRED = "written_spec_preferred"
    FREQUENT_REVIEW_PREFERRED = "frequent_review_preferred"
    ONSITE_PREFERRED = "onsite_preferred"
