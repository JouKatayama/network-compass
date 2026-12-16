"""Authorisation + audit in one place: every guarded call is logged, allowed or denied."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Protocol
from uuid import uuid4

from app.growth.domain.governance import (
    Actor,
    AuditOutcome,
    GrowthAction,
    GrowthAuditEvent,
    is_allowed,
)


class AccessDeniedError(PermissionError):
    pass


class AuditStore(Protocol):
    def append(self, event: GrowthAuditEvent) -> None: ...

    def list_recent(self, limit: int) -> tuple[GrowthAuditEvent, ...]: ...


class AccessGate:
    def __init__(
        self,
        store: AuditStore,
        actor: Actor,
        *,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        new_id: Callable[[], str] = lambda: f"growth-audit-{uuid4().hex}",
    ) -> None:
        self._store = store
        self.actor = actor
        self._now = now
        self._new_id = new_id

    def _log(
        self,
        action: GrowthAction,
        outcome: AuditOutcome,
        target_id: str | None,
        detail: str | None,
    ) -> None:
        self._store.append(
            GrowthAuditEvent(
                event_id=self._new_id(),
                occurred_at=self._now(),
                actor_role=self.actor.role,
                actor_id=self.actor.actor_id,
                action=action,
                outcome=outcome,
                target_id=target_id,
                detail=detail,
            )
        )

    def require(
        self, action: GrowthAction, *, target_id: str | None = None, detail: str | None = None
    ) -> None:
        """Log the attempt first, then refuse if the role may not do this."""
        allowed = is_allowed(self.actor.role, action)
        self._log(
            action, AuditOutcome.ALLOWED if allowed else AuditOutcome.DENIED, target_id, detail
        )
        if not allowed:
            raise AccessDeniedError(action.value)

    def hidden(self, action: GrowthAction, *, detail: str = "not_found") -> None:
        """The role may do this kind of thing, but there is nothing of theirs to do it to."""
        self._log(action, AuditOutcome.DENIED, None, detail)

    def recent(self, limit: int) -> tuple[GrowthAuditEvent, ...]:
        return self._store.list_recent(limit)
