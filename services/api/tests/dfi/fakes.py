from collections.abc import Callable
from datetime import datetime, timedelta
from itertools import count

from app.dfi.application.access import AccessGate
from app.dfi.application.service import JudgmentService
from app.dfi.application.views import NewJudgment
from app.dfi.domain.delegation import Delegation
from app.dfi.domain.fixtures import SYNTHETIC_SOURCES_V1, SYNTHETIC_TASKS_V1
from app.dfi.domain.flow import JudgmentEvent
from app.dfi.domain.governance import Actor, DfiAuditEvent, DfiRole
from app.dfi.domain.request import JudgmentRequest
from app.dfi.domain.sources import SourceCatalog
from app.dfi.domain.work import Task, TaskPlan
from tests.dfi.support import DUE, NOW, POLICY


class MemoryEvents:
    def __init__(self) -> None:
        self.rows: list[tuple[str, JudgmentEvent]] = []

    def append(self, request_id: str, event: JudgmentEvent) -> None:
        self.rows.append((request_id, event))

    def list_for(self, request_id: str) -> tuple[JudgmentEvent, ...]:
        return tuple(e for r, e in self.rows if r == request_id)


class MemoryRequests:
    def __init__(self, events: MemoryEvents | None = None) -> None:
        self.rows: dict[str, JudgmentRequest] = {}
        self.events = events if events is not None else MemoryEvents()

    def get(self, request_id: str) -> JudgmentRequest | None:
        return self.rows.get(request_id)

    def save(self, request: JudgmentRequest) -> None:
        self.rows[request.request_id] = request

    def save_moved(self, request: JudgmentRequest, event: JudgmentEvent) -> None:
        self.rows[request.request_id] = request
        self.events.append(request.request_id, event)

    def list_all(self) -> tuple[JudgmentRequest, ...]:
        return tuple(self.rows[k] for k in sorted(self.rows))


class MemoryPlans:
    def __init__(self) -> None:
        self.rows: dict[str, TaskPlan] = {}

    def list_all(self) -> tuple[TaskPlan, ...]:
        return tuple(self.rows[k] for k in sorted(self.rows))

    def save(self, plan: TaskPlan) -> None:
        self.rows[plan.task_id] = plan

    def delete(self, task_id: str) -> None:
        self.rows.pop(task_id, None)


class MemoryAudit:
    def __init__(self) -> None:
        self.rows: list[DfiAuditEvent] = []

    def append(self, event: DfiAuditEvent) -> None:
        self.rows.append(event)

    def list_recent(self, limit: int) -> tuple[DfiAuditEvent, ...]:
        return tuple(reversed(self.rows))[:limit]


class World:
    """Shared stores and a movable clock; each person gets their own service."""

    def __init__(self) -> None:
        self.events = MemoryEvents()
        self.requests = MemoryRequests(self.events)
        self.audit = MemoryAudit()
        self.now: datetime = NOW
        self.catalog: SourceCatalog = SYNTHETIC_SOURCES_V1
        self.delegations: tuple[Delegation, ...] = ()
        self.plans = MemoryPlans()
        self.tasks: tuple[Task, ...] = SYNTHETIC_TASKS_V1
        self._ids = count(1)

    def service(self, role: DfiRole, actor_id: str) -> JudgmentService:
        gate = AccessGate(self.audit, Actor(role=role, actor_id=actor_id), now=lambda: self.now)
        return JudgmentService(
            self.requests,
            self.events,
            POLICY,
            gate,
            self.catalog,
            self.tasks,
            self.delegations,
            plans=self.plans,
            clock=lambda: self.now,
            new_id=self._next_id,
        )

    def _next_id(self) -> str:
        return f"jdg-{next(self._ids)}"

    def pass_deadline(self) -> None:
        self.now = DUE + timedelta(hours=1)


def new_judgment(
    decision_type: str = "verification_scope_change", **changes: object
) -> NewJudgment:
    base: dict[str, object] = {
        "project_ref": "project-demo-a",
        "task_ref": "task-02",
        "question": "合成データの検証対象を追加するか",
        "decision_type": decision_type,
        "due_at": DUE,
    }
    return NewJudgment.model_validate({**base, **changes})


Factory = Callable[[DfiRole, str], JudgmentService]
