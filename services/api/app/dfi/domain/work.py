"""Work that can continue while a judgment is pending (S3, DR-27). Pure and read-only.

Safety is never inferred. A task is only "safe preparation" when someone explicitly marked it as
preparation. A task whose kind nobody set is blocked as `unknown_dependency`, and a task that
depends on a judgment is never safe while that judgment is open.
"""

from enum import StrEnum

from app.dfi.domain.base import DfiModel, Identifier, Text
from app.dfi.domain.enums import OPEN_STATUSES
from app.dfi.domain.request import JudgmentRequest


class WorkKind(StrEnum):
    """Set explicitly by the PL. There is no default."""

    PREPARATION = "preparation"  # does not depend on any pending judgment
    DEPENDENT = "dependent"  # builds on the outcome of a judgment


class Continuation(StrEnum):
    SAFE_PREPARATION = "safe_preparation"
    WAITS_FOR_JUDGMENT = "waits_for_judgment"
    UNKNOWN_DEPENDENCY = "unknown_dependency"
    NO_PENDING_JUDGMENT = "no_pending_judgment"


BLOCKED = frozenset({Continuation.WAITS_FOR_JUDGMENT, Continuation.UNKNOWN_DEPENDENCY})


class Task(DfiModel):
    task_id: Identifier
    project_ref: Identifier
    title: Text
    work_kind: WorkKind | None = None


def is_pending_for(task: Task, request: JudgmentRequest) -> bool:
    return (
        request.task_ref == task.task_id
        and request.project_ref == task.project_ref
        and request.status in OPEN_STATUSES
    )


def classify_task(task: Task, requests: tuple[JudgmentRequest, ...]) -> Continuation:
    """Decided from every request, so what a viewer may see never changes the answer."""
    if task.work_kind is None:
        return Continuation.UNKNOWN_DEPENDENCY
    if not any(is_pending_for(task, r) for r in requests):
        return Continuation.NO_PENDING_JUDGMENT
    if task.work_kind is WorkKind.PREPARATION:
        return Continuation.SAFE_PREPARATION
    return Continuation.WAITS_FOR_JUDGMENT


def pending_request(task: Task, requests: tuple[JudgmentRequest, ...]) -> JudgmentRequest | None:
    return next((r for r in requests if is_pending_for(task, r)), None)
