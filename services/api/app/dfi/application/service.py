"""Judgment requests for one actor: who may see what, and who may do what (ADR-018 S1).

Seeing is decided on the data. A requester sees their own requests. A reviewer sees only the
requests their role owns right now, never their own, and never a draft. Anything else is
reported as not found, so a refusal says nothing about whether a request exists.
"""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Protocol
from uuid import uuid4

from app.dfi.application.access import AccessGate
from app.dfi.application.views import (
    EscalationReason,
    NewJudgment,
    PlanBody,
    RequestView,
    TaskView,
)
from app.dfi.domain.analytics import AnalyticsReport, summarize
from app.dfi.domain.delegation import Delegation
from app.dfi.domain.enums import OPEN_STATUSES
from app.dfi.domain.flow import (
    JudgmentEvent,
    Transition,
    cancel,
    escalate,
    is_overdue,
    may_review,
    record_agreement,
    record_decline,
    request_information,
    resubmit,
    reviewing_roles,
    submit,
    usable_delegation,
    withdraw,
)
from app.dfi.domain.governance import DfiAction, is_allowed
from app.dfi.domain.policy import PolicySet
from app.dfi.domain.request import JudgmentRequest, Reviewer, RevisionContent
from app.dfi.domain.sources import (
    SourceCatalog,
    SourceView,
    require_readable,
    visible_sources,
)
from app.dfi.domain.work import (
    BLOCKED,
    Task,
    TaskPlan,
    assess_readiness,
    classify_task,
    pending_request,
    would_cycle,
)


class UnknownRequestError(LookupError):
    pass


class UnknownTaskError(LookupError):
    pass


class RequestStore(Protocol):
    def get(self, request_id: str) -> JudgmentRequest | None: ...

    def save(self, request: JudgmentRequest) -> None: ...

    def save_moved(self, request: JudgmentRequest, event: JudgmentEvent) -> None:
        """Save a moved request and its history entry together, or neither (FR-DFI-01.12)."""
        ...

    def list_all(self) -> tuple[JudgmentRequest, ...]: ...


class EventStore(Protocol):
    def append(self, request_id: str, event: JudgmentEvent) -> None: ...

    def list_for(self, request_id: str) -> tuple[JudgmentEvent, ...]: ...


class PlanStore(Protocol):
    def list_all(self) -> tuple[TaskPlan, ...]: ...

    def save(self, plan: TaskPlan) -> None: ...

    def delete(self, task_id: str) -> None: ...


class JudgmentService:
    def __init__(
        self,
        requests: RequestStore,
        events: EventStore,
        policy: PolicySet,
        gate: AccessGate,
        sources: SourceCatalog | None = None,
        tasks: tuple[Task, ...] = (),
        delegations: tuple[Delegation, ...] = (),
        min_cell: int | None = None,
        plans: PlanStore | None = None,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        new_id: Callable[[], str] = lambda: f"jdg-{uuid4().hex[:12]}",
    ) -> None:
        self._requests = requests
        self._events = events
        self._policy = policy
        self._gate = gate
        self._sources = sources or SourceCatalog()
        self._tasks = tasks
        self._delegations = delegations
        self._min_cell = min_cell
        self._plans = plans
        self._clock = clock
        self._new_id = new_id

    # ---- what a person can see ----

    @property
    def _actor_id(self) -> str:
        return self._gate.actor.actor_id

    def _delegation_for(self, request: JudgmentRequest) -> Delegation | None:
        """Only a role that may review at all can use a delegation (it adds scope, not rights)."""
        if not is_allowed(self._gate.actor.role, DfiAction.REVIEW_REQUEST):
            return None
        return usable_delegation(request, self._delegations, self._actor_id, self._clock())

    def _reviewer(self, request: JudgmentRequest) -> Reviewer:
        return Reviewer(
            reviewer_ref=self._actor_id,
            role=self._gate.actor.role.value,
            delegation=self._delegation_for(request),
        )

    def _visible(self, request: JudgmentRequest) -> bool:
        if request.requester_ref == self._actor_id:
            return True
        if request.status not in OPEN_STATUSES:
            return False
        return (
            self._gate.actor.role.value in reviewing_roles(request)
            or self._delegation_for(request) is not None
        )

    @property
    def _role(self) -> str:
        return self._gate.actor.role.value

    def _view(self, request: JudgmentRequest) -> RequestView:
        reviewer = self._reviewer(request)
        seen = visible_sources(self._sources, self._role, request.source_refs)
        return RequestView(
            request=request.model_copy(update={"source_refs": tuple(s.source_id for s in seen)}),
            sources=seen,
            overdue=is_overdue(request, self._clock()),
            is_mine=request.requester_ref == self._actor_id,
            can_review=may_review(request, reviewer, self._clock()),
            via_delegation=(
                reviewer.delegation.delegation_id
                if reviewer.delegation and self._role not in reviewing_roles(request)
                else None
            ),
        )

    def _find(self, request_id: str, action: DfiAction) -> JudgmentRequest:
        request = self._requests.get(request_id)
        if request is None or not self._visible(request):
            self._gate.hidden(action, target_id=request_id)
            raise UnknownRequestError(request_id)
        return request

    def _own(self, request_id: str, action: DfiAction) -> JudgmentRequest:
        self._gate.require(action, target_id=request_id)
        return self._find(request_id, action)

    def _review(self, request_id: str, detail: str) -> JudgmentRequest:
        self._gate.require(DfiAction.REVIEW_REQUEST, target_id=request_id, detail=detail)
        return self._find(request_id, DfiAction.REVIEW_REQUEST)

    def _commit(self, moved: Transition) -> RequestView:
        self._requests.save_moved(moved.request, moved.event)
        return self._view(moved.request)

    # ---- reading ----

    def get(self, request_id: str) -> RequestView:
        self._gate.require(DfiAction.VIEW_REQUEST, target_id=request_id)
        return self._view(self._find(request_id, DfiAction.VIEW_REQUEST))

    def inbox(self) -> tuple[RequestView, ...]:
        self._gate.require(DfiAction.VIEW_REQUEST, detail="inbox")
        mine = sorted(
            (r for r in self._requests.list_all() if self._visible(r)),
            key=lambda r: (r.due_at, r.request_id),
        )
        return tuple(self._view(r) for r in mine)

    def history(self, request_id: str) -> tuple[JudgmentEvent, ...]:
        self._gate.require(DfiAction.VIEW_REQUEST, target_id=request_id, detail="history")
        self._find(request_id, DfiAction.VIEW_REQUEST)
        return self._events.list_for(request_id)

    # ---- the requester ----

    def tasks(self, project_ref: str | None = None) -> tuple[TaskView, ...]:
        """Read-only. The kind of each task is set elsewhere; this never guesses or changes it."""
        self._gate.require(DfiAction.VIEW_REQUEST, detail="tasks")
        requests = self._requests.list_all()
        plans = {p.task_id: p for p in self._plans.list_all()} if self._plans else {}
        today = self._clock().date()
        views = []
        for task in self._tasks:
            if project_ref is not None and task.project_ref != project_ref:
                continue
            state = classify_task(task, requests)
            waiting = pending_request(task, requests)
            visible = waiting is not None and self._visible(waiting)
            views.append(
                TaskView(
                    task=task,
                    continuation=state,
                    blocked=state in BLOCKED,
                    pending_request_id=waiting.request_id if waiting and visible else None,
                    plan=plans.get(task.task_id),
                    readiness=assess_readiness(
                        task, tasks=self._tasks, plans=plans, requests=requests, today=today
                    ),
                )
            )
        return tuple(views)

    def _task(self, task_id: str) -> Task:
        task = next((t for t in self._tasks if t.task_id == task_id), None)
        if task is None:
            self._gate.hidden(DfiAction.PLAN_TASK, target_id=task_id)
            raise UnknownTaskError(task_id)
        return task

    def plan_task(self, task_id: str, data: PlanBody) -> TaskView:
        """Only the PL. A loop is refused; an unknown dependency is saved and blocks the task."""
        self._gate.require(DfiAction.PLAN_TASK, target_id=task_id, detail="plan")
        if self._plans is None:
            raise RuntimeError("no store for task plans")
        task = self._task(task_id)
        plan = TaskPlan(
            task_id=task.task_id,
            project_ref=task.project_ref,
            depends_on=data.depends_on,
            required_level=data.required_level,
            due_on=data.due_on,
        )
        others = {p.task_id: p for p in self._plans.list_all() if p.task_id != task_id}
        if would_cycle(task_id, plan.depends_on, others):
            raise ValueError("the dependencies make a loop")
        self._plans.save(plan)
        return self._task_view(task_id)

    def clear_plan(self, task_id: str) -> TaskView:
        """Back to unknown, which stops the task. Only the PL."""
        self._gate.require(DfiAction.PLAN_TASK, target_id=task_id, detail="clear")
        if self._plans is None:
            raise RuntimeError("no store for task plans")
        self._task(task_id)
        self._plans.delete(task_id)
        return self._task_view(task_id)

    def _task_view(self, task_id: str) -> TaskView:
        return next(v for v in self.tasks() if v.task.task_id == task_id)

    def analytics(self) -> AnalyticsReport:
        """Per kind of judgment, never per person. Small cells are suppressed once a size is set."""
        self._gate.require(DfiAction.VIEW_ANALYSIS, detail="analytics")
        requests = self._requests.list_all()
        events = {r.request_id: self._events.list_for(r.request_id) for r in requests}
        return summarize(requests, events, now=self._clock(), min_cell=self._min_cell)

    def readable_sources(self) -> tuple[SourceView, ...]:
        self._gate.require(DfiAction.VIEW_REQUEST, detail="sources")
        return self._sources.readable_by(self._role)

    def create(self, data: NewJudgment) -> RequestView:
        self._gate.require(DfiAction.CREATE_REQUEST)
        require_readable(self._sources, self._role, data.source_refs)
        request = JudgmentRequest(
            request_id=self._new_id(),
            project_ref=data.project_ref,
            task_ref=data.task_ref,
            requester_ref=self._actor_id,
            question=data.question,
            decision_type=data.decision_type,
            risk_flags=data.risk_flags,
            options=data.options,
            source_refs=data.source_refs,
            purpose=data.purpose,
            impact_if_undecided=data.impact_if_undecided,
            due_at=data.due_at,
        )
        self._requests.save(request)
        return self._view(request)

    def submit(self, request_id: str) -> RequestView:
        request = self._own(request_id, DfiAction.EDIT_OWN_REQUEST)
        return self._commit(
            submit(request, actor_ref=self._actor_id, policy=self._policy, now=self._clock())
        )

    def withdraw(self, request_id: str) -> RequestView:
        request = self._own(request_id, DfiAction.EDIT_OWN_REQUEST)
        return self._commit(withdraw(request, actor_ref=self._actor_id, now=self._clock()))

    def cancel(self, request_id: str) -> RequestView:
        request = self._own(request_id, DfiAction.EDIT_OWN_REQUEST)
        return self._commit(cancel(request, actor_ref=self._actor_id, now=self._clock()))

    def resubmit(self, request_id: str, content: RevisionContent) -> RequestView:
        request = self._own(request_id, DfiAction.EDIT_OWN_REQUEST)
        require_readable(self._sources, self._role, content.source_refs)
        return self._commit(
            resubmit(
                request,
                actor_ref=self._actor_id,
                content=content,
                policy=self._policy,
                now=self._clock(),
            )
        )

    # ---- the reviewer ----

    def request_information(self, request_id: str, reason: str) -> RequestView:
        request = self._review(request_id, "request_information")
        return self._commit(
            request_information(
                request, reviewer=self._reviewer(request), reason=reason, now=self._clock()
            )
        )

    def record_agreement(self, request_id: str, expected_revision: int) -> RequestView:
        request = self._review(request_id, "record_agreement")
        return self._commit(
            record_agreement(
                request,
                reviewer=self._reviewer(request),
                expected_revision=expected_revision,
                now=self._clock(),
            )
        )

    def record_decline(self, request_id: str, expected_revision: int, reason: str) -> RequestView:
        request = self._review(request_id, "record_decline")
        return self._commit(
            record_decline(
                request,
                reviewer=self._reviewer(request),
                expected_revision=expected_revision,
                reason=reason,
                now=self._clock(),
            )
        )

    def escalate(self, request_id: str, reason: EscalationReason) -> RequestView:
        """Either party may ask; the registered next owner is still the only one who can record."""
        self._gate.require(DfiAction.VIEW_REQUEST, target_id=request_id, detail="escalate")
        request = self._find(request_id, DfiAction.VIEW_REQUEST)
        return self._commit(
            escalate(request, actor_ref=self._actor_id, reason=reason, now=self._clock())
        )
