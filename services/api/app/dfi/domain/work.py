"""Work that can continue while a judgment is pending (S3, DR-27). Pure and read-only.

Safety is never inferred. A task is only "safe preparation" when someone explicitly marked it as
preparation. A task whose kind nobody set is blocked as `unknown_dependency`, and a task that
depends on a judgment is never safe while that judgment is open.
"""

from datetime import date
from enum import StrEnum

from pydantic import field_validator, model_validator

from app.dfi.domain.base import DfiModel, Identifier, Text
from app.dfi.domain.enums import OPEN_STATUSES, JudgmentLevel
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


# ---- what a PL declares about a task, and whether it can be done now (ADR-021 S-2b) ----

MAX_DEPENDENCIES = 10
_PLANNABLE = frozenset({JudgmentLevel.L1, JudgmentLevel.L2, JudgmentLevel.L3})


class TaskPlan(DfiModel):
    """Declared by the PL, never inferred. A task with no plan is unknown, and unknown stops."""

    task_id: Identifier
    project_ref: Identifier
    depends_on: tuple[Identifier, ...] = ()  # tasks that must come first (same project)
    required_level: JudgmentLevel  # the level of authority the work needs; never the formal route
    due_on: date

    @field_validator("required_level")
    @classmethod
    def _never_the_formal_route(cls, level: JudgmentLevel) -> JudgmentLevel:
        if level not in _PLANNABLE:
            raise ValueError("a task cannot require the formal approval route")
        return level

    @model_validator(mode="after")
    def _dependencies_are_sane(self) -> "TaskPlan":
        if len(self.depends_on) > MAX_DEPENDENCIES:
            raise ValueError(f"at most {MAX_DEPENDENCIES} dependencies")
        if len(set(self.depends_on)) != len(self.depends_on):
            raise ValueError("a dependency is listed twice")
        if self.task_id in self.depends_on:
            raise ValueError("a task cannot depend on itself")
        return self


class Readiness(StrEnum):
    READY = "ready"
    BLOCKED = "blocked"
    UNKNOWN = "unknown"


class ReadinessReason(StrEnum):
    PLAN_MISSING = "plan_missing"
    KIND_UNKNOWN = "kind_unknown"
    WAITS_FOR_JUDGMENT = "waits_for_judgment"
    DEPENDENCY_UNKNOWN = "dependency_unknown"
    DEPENDENCY_WAITING = "dependency_waiting"
    DEPENDENCY_CYCLE = "dependency_cycle"
    PAST_DUE = "past_due"


class TaskReadiness(DfiModel):
    state: Readiness
    reasons: tuple[ReadinessReason, ...] = ()


def would_cycle(task_id: str, depends_on: tuple[str, ...], plans: dict[str, TaskPlan]) -> bool:
    """True if `task_id` depending on `depends_on` would make a loop (counting what is stored)."""
    seen: set[str] = set()
    stack = list(depends_on)
    while stack:
        current = stack.pop()
        if current == task_id:
            return True
        if current in seen:
            continue
        seen.add(current)
        plan = plans.get(current)
        if plan is not None:
            stack.extend(plan.depends_on)
    return False


def leads_into_loop(task_id: str, plans: dict[str, TaskPlan]) -> bool:
    """True if the task, or anything it depends on, directly or not, is part of a loop."""
    seen: set[str] = set()
    stack = [task_id]
    while stack:
        current = stack.pop()
        if current in seen:
            continue
        seen.add(current)
        plan = plans.get(current)
        if plan is None:
            continue
        if would_cycle(current, plan.depends_on, plans):
            return True
        stack.extend(plan.depends_on)
    return False


def assess_readiness(
    task: Task,
    *,
    tasks: tuple[Task, ...],
    plans: dict[str, TaskPlan],
    requests: tuple[JudgmentRequest, ...],
    today: date,
) -> TaskReadiness:
    """Ready only when nothing is unknown and nothing blocks. One missing fact stops the task.

    "Finished" is not tracked here: a dependency counts as settled when it has a plan and no open
    judgment of its own. Whether the work itself is done is outside this tool.
    """
    reasons: list[ReadinessReason] = []
    plan = plans.get(task.task_id)
    if plan is None:
        reasons.append(ReadinessReason.PLAN_MISSING)
    if task.work_kind is None:
        reasons.append(ReadinessReason.KIND_UNKNOWN)
    if classify_task(task, requests) is Continuation.WAITS_FOR_JUDGMENT:
        reasons.append(ReadinessReason.WAITS_FOR_JUDGMENT)
    if plan is not None:
        by_id = {t.task_id: t for t in tasks if t.project_ref == task.project_ref}
        if leads_into_loop(task.task_id, plans):
            reasons.append(ReadinessReason.DEPENDENCY_CYCLE)
        for dep_id in plan.depends_on:
            dep = by_id.get(dep_id)
            if dep is None or dep_id not in plans:
                reasons.append(ReadinessReason.DEPENDENCY_UNKNOWN)
            elif any(is_pending_for(dep, r) for r in requests):
                reasons.append(ReadinessReason.DEPENDENCY_WAITING)
        if today > plan.due_on:
            reasons.append(ReadinessReason.PAST_DUE)
    unique = tuple(dict.fromkeys(reasons))
    unknown = {ReadinessReason.PLAN_MISSING, ReadinessReason.KIND_UNKNOWN}
    if unknown & set(unique):
        return TaskReadiness(state=Readiness.UNKNOWN, reasons=unique)
    if unique:
        return TaskReadiness(state=Readiness.BLOCKED, reasons=unique)
    return TaskReadiness(state=Readiness.READY)
