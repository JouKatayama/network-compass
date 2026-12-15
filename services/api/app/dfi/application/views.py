from datetime import date
from typing import Literal

from pydantic import AwareDatetime

from app.dfi.domain.base import DfiModel, Identifier, Text
from app.dfi.domain.enums import JudgmentLevel, ReasonCode, RiskFlag
from app.dfi.domain.request import JudgmentRequest, Options, SourceRefs
from app.dfi.domain.sources import SourceView
from app.dfi.domain.work import Continuation, Task, TaskPlan, TaskReadiness

DISCLAIMER = "合成データ・Shadow Mode。これは判断の記録であり、正式な承認ではありません。"


class NewJudgment(DfiModel):
    project_ref: Identifier
    task_ref: Identifier | None = None
    question: Text
    decision_type: Identifier
    risk_flags: tuple[RiskFlag, ...] = ()
    options: Options = ()
    source_refs: SourceRefs = ()
    purpose: Text | None = None
    impact_if_undecided: Text | None = None
    due_at: AwareDatetime


class ReasonBody(DfiModel):
    reason: Text


class AgreementBody(DfiModel):
    expected_revision: int


class DeclineBody(DfiModel):
    expected_revision: int
    reason: Text


EscalationReason = Literal[ReasonCode.DUE_DATE_PASSED, ReasonCode.AUTHORITY_NOT_FOUND]


class EscalationBody(DfiModel):
    reason: EscalationReason


class RequestView(DfiModel):
    request: JudgmentRequest
    overdue: bool
    is_mine: bool
    can_review: bool
    # Only what this viewer may read. A source they cannot read is simply absent: no title,
    # no id and no count.
    sources: tuple[SourceView, ...] = ()
    # The recorded delegation this viewer would review under, if their own role does not own it.
    via_delegation: Identifier | None = None
    disclaimer: str = DISCLAIMER


class PlanBody(DfiModel):
    """What the PL declares. The project comes from the task, never from the caller."""

    depends_on: tuple[Identifier, ...] = ()
    required_level: JudgmentLevel
    due_on: date


class TaskView(DfiModel):
    task: Task
    continuation: Continuation
    blocked: bool
    # Only when the viewer may see that request; otherwise the state alone is shown.
    pending_request_id: Identifier | None = None
    # What the PL declared (None = nothing yet, which is unknown, not "free"), and the result.
    plan: TaskPlan | None
    readiness: TaskReadiness
