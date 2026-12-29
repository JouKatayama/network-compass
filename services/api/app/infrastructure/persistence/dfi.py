from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dfi.domain.flow import JudgmentEvent
from app.dfi.domain.governance import DfiAuditEvent
from app.dfi.domain.request import JudgmentRequest
from app.dfi.domain.work import TaskPlan
from app.infrastructure.persistence.models import (
    DfiAuditEventRecord,
    DfiEventRecord,
    DfiRequestRecord,
    DfiTaskPlanRecord,
)

# Fields a judgment request gained in v7 (ADR-021 S-1). Left out of the record while empty, so the
# code from before v7 (tag pre-ui-redesign), whose models refuse unknown fields, can still read it.
ADDED_IN_V7_REQUEST = ("purpose", "impact_if_undecided")


def _event_record(request_id: str, event: JudgmentEvent) -> DfiEventRecord:
    return DfiEventRecord(
        event_id=f"dfi-ev-{uuid4().hex}",
        request_id=request_id,
        occurred_at=event.occurred_at,
        payload=event.model_dump_json(),
    )


class SqlAlchemyDfiRequestStore:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, request_id: str) -> JudgmentRequest | None:
        record = self._session.get(DfiRequestRecord, request_id)
        return None if record is None else JudgmentRequest.model_validate_json(record.payload)

    def save(self, request: JudgmentRequest) -> None:
        self._merge(request)
        self._session.commit()

    def save_moved(self, request: JudgmentRequest, event: JudgmentEvent) -> None:
        """The request's new state and its history entry in one commit (FR-DFI-01.12)."""
        self._merge(request)
        self._session.add(_event_record(request.request_id, event))
        self._session.commit()

    def _merge(self, request: JudgmentRequest) -> None:
        self._session.merge(
            DfiRequestRecord(
                request_id=request.request_id,
                requester_ref=request.requester_ref,
                status=request.status.value,
                updated_at=datetime.now(UTC),
                payload=request.model_dump_json(
                    exclude={name for name in ADDED_IN_V7_REQUEST if getattr(request, name) is None}
                ),
            )
        )

    def list_all(self) -> tuple[JudgmentRequest, ...]:
        rows = self._session.scalars(select(DfiRequestRecord).order_by(DfiRequestRecord.request_id))
        return tuple(JudgmentRequest.model_validate_json(r.payload) for r in rows)


class SqlAlchemyDfiTaskPlanStore:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_all(self) -> tuple[TaskPlan, ...]:
        rows = self._session.scalars(select(DfiTaskPlanRecord).order_by(DfiTaskPlanRecord.task_id))
        return tuple(TaskPlan.model_validate_json(r.payload) for r in rows)

    def save(self, plan: TaskPlan) -> None:
        self._session.merge(
            DfiTaskPlanRecord(
                task_id=plan.task_id,
                project_ref=plan.project_ref,
                updated_at=datetime.now(UTC),
                payload=plan.model_dump_json(),
            )
        )
        self._session.commit()

    def delete(self, task_id: str) -> None:
        record = self._session.get(DfiTaskPlanRecord, task_id)
        if record is not None:
            self._session.delete(record)
            self._session.commit()


class SqlAlchemyDfiEventStore:
    def __init__(self, session: Session) -> None:
        self._session = session

    def append(self, request_id: str, event: JudgmentEvent) -> None:
        self._session.add(_event_record(request_id, event))
        self._session.commit()

    def list_for(self, request_id: str) -> tuple[JudgmentEvent, ...]:
        rows = self._session.scalars(
            select(DfiEventRecord)
            .where(DfiEventRecord.request_id == request_id)
            .order_by(DfiEventRecord.occurred_at, DfiEventRecord.event_id)
        )
        return tuple(JudgmentEvent.model_validate_json(r.payload) for r in rows)


class SqlAlchemyDfiAuditStore:
    def __init__(self, session: Session) -> None:
        self._session = session

    def append(self, event: DfiAuditEvent) -> None:
        self._session.add(
            DfiAuditEventRecord(
                event_id=event.event_id,
                occurred_at=event.occurred_at,
                actor_id=event.actor_id,
                payload=event.model_dump_json(),
            )
        )
        self._session.commit()

    def list_recent(self, limit: int) -> tuple[DfiAuditEvent, ...]:
        rows = self._session.scalars(
            select(DfiAuditEventRecord)
            .order_by(DfiAuditEventRecord.occurred_at.desc(), DfiAuditEventRecord.event_id.desc())
            .limit(limit)
        )
        return tuple(DfiAuditEvent.model_validate_json(r.payload) for r in rows)
