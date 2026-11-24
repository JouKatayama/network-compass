"""Authorisation + audit in one place: every guarded call is logged, allowed or denied."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Protocol
from uuid import uuid4

from app.tste.domain.governance import (
    Action,
    Actor,
    AuditEvent,
    AuditOutcome,
    is_allowed,
)


class AccessDeniedError(PermissionError):
    pass


class AuditStore(Protocol):
    def append(self, event: AuditEvent) -> None: ...

    def list_recent(self, limit: int) -> tuple[AuditEvent, ...]: ...

    def list_by_actor(self, actor_id: str, limit: int) -> tuple[AuditEvent, ...]: ...


class AccessGate:
    def __init__(
        self,
        store: AuditStore,
        actor: Actor,
        *,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        new_id: Callable[[], str] = lambda: f"audit-{uuid4().hex}",
        person_id: str | None = None,
        person_linked_only: bool = False,
    ) -> None:
        self._store = store
        self.actor = actor
        # Set only when identity is verified: the dataset person this login is linked to.
        self.person_id = person_id
        self.person_linked_only = person_linked_only
        self._now = now
        self._new_id = new_id

    def _log(
        self,
        action: Action,
        outcome: AuditOutcome,
        run_id: str | None,
        target_id: str | None,
        detail: str | None,
    ) -> None:
        self._store.append(
            AuditEvent(
                event_id=self._new_id(),
                occurred_at=self._now(),
                actor_role=self.actor.role,
                actor_id=self.actor.actor_id,
                action=action,
                outcome=outcome,
                run_id=run_id,
                target_id=target_id,
                detail=detail,
            )
        )

    def require(
        self,
        action: Action,
        *,
        run_id: str | None = None,
        target_id: str | None = None,
        detail: str | None = None,
    ) -> None:
        """Log the attempt first, then refuse if the role may not do this."""
        allowed = is_allowed(self.actor.role, action)
        self._log(
            action,
            AuditOutcome.ALLOWED if allowed else AuditOutcome.DENIED,
            run_id,
            target_id,
            detail,
        )
        if not allowed:
            raise AccessDeniedError(action.value)

    def note(
        self,
        action: Action,
        *,
        run_id: str | None = None,
        target_id: str | None = None,
        detail: str | None = None,
    ) -> None:
        """Record a follow-up fact about an already authorised call (e.g. an override)."""
        self._log(action, AuditOutcome.ALLOWED, run_id, target_id, detail)

    def recent(self, limit: int) -> tuple[AuditEvent, ...]:
        return self._store.list_recent(limit)

    def own_events(self, limit: int) -> tuple[AuditEvent, ...]:
        """Only what this actor did themselves; never anyone else's activity."""
        if self.actor.actor_id is None:
            return ()
        return self._store.list_by_actor(self.actor.actor_id, limit)
