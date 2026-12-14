from typing import Annotated, Literal

from pydantic import AfterValidator, AwareDatetime, Field

from app.dfi.domain.base import DfiModel, Identifier, Text
from app.dfi.domain.delegation import Delegation
from app.dfi.domain.enums import JudgmentStatus, RiskFlag
from app.dfi.domain.policy import Classification


def _distinct(values: tuple[str, ...]) -> tuple[str, ...]:
    if len(set(values)) != len(values):
        raise ValueError("entries must be distinct")
    return values


# What the requester offers as choices, and which catalogued sources they point to (ids only).
Options = Annotated[tuple[Text, ...], Field(max_length=5), AfterValidator(_distinct)]
SourceRefs = Annotated[tuple[Identifier, ...], Field(max_length=10), AfterValidator(_distinct)]


class JudgmentRequest(DfiModel):
    """A request for a person to judge something. Synthetic data, Shadow Mode only."""

    request_id: Identifier
    project_ref: Identifier
    task_ref: Identifier | None = None
    requester_ref: Identifier
    question: Text
    decision_type: Identifier
    risk_flags: tuple[RiskFlag, ...] = ()
    options: Options = ()
    source_refs: SourceRefs = ()
    # What the requester says the judgment is for, and what happens if nobody judges (ADR-021 S-1).
    # Free text the requester writes: shown to the requester and to a reviewer who may read the
    # request, kept only here, and never copied into an event, the audit or a count. No
    # recommended option is recorded: the options are equals.
    purpose: Text | None = None
    impact_if_undecided: Text | None = None
    due_at: AwareDatetime
    revision: int = Field(default=1, ge=1)
    status: JudgmentStatus = JudgmentStatus.DRAFT
    classification: Classification | None = None
    # What the reviewer wrote when asking for information or declining. Shown to the requester,
    # replaced on resubmission, and never copied into an event.
    review_note: Text | None = None
    data_class: Literal["synthetic"] = "synthetic"
    mode: Literal["shadow"] = "shadow"


class Reviewer(DfiModel):
    reviewer_ref: Identifier
    role: Identifier
    # A recorded delegation the reviewer relies on; checked again at the moment of review.
    delegation: Delegation | None = None


class RevisionContent(DfiModel):
    """What the requester changes when answering a request for information."""

    question: Text
    decision_type: Identifier
    risk_flags: tuple[RiskFlag, ...] = ()
    options: Options = ()
    source_refs: SourceRefs = ()
    purpose: Text | None = None
    impact_if_undecided: Text | None = None
    due_at: AwareDatetime
