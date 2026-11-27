from enum import StrEnum


class ReuseRights(StrEnum):
    """Whether an asset may be reused. Seeing that it exists is never the same as this."""

    PERMITTED = "permitted"
    REQUIRES_APPROVAL = "requires_approval"
    NOT_PERMITTED = "not_permitted"
    UNKNOWN = "unknown"


class Purpose(StrEnum):
    """TCI's own purpose. It is not the TSTE purpose, and one never stands in for the other."""

    TEAM_CONTEXT = "team_context"


class AssetKind(StrEnum):
    DOCUMENT = "document"
    TEMPLATE = "template"
    AGENT = "agent"


class BlockKind(StrEnum):
    """The five blocks of a project catch-up, in the order they are shown."""

    GOAL_AND_CONTEXT = "goal_and_context"
    MY_ASSIGNMENTS = "my_assignments"
    DECISIONS = "decisions"
    MUST_READ = "must_read"
    REVIEW_METHOD = "review_method"


class ItemKind(StrEnum):
    KNOWLEDGE = "knowledge"
    WORK = "work"


class ReasonCode(StrEnum):
    """Why something is shown. TCI's own names; none is shared with the TSTE reason codes."""

    KNOWLEDGE_REUSE = "KNOWLEDGE_REUSE"
    TASK_SKILL_RELEVANCE = "TASK_SKILL_RELEVANCE"
    PROJECT_ONBOARDING = "PROJECT_ONBOARDING"
