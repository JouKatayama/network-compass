"""The member-facing 30-day plan. Each call is authorised and logged before anything is looked up.

Everything is the caller's own: the plan is built for the member who asks, the checks and the
items they added are stored under their id, and nothing here reads another member's. The audit
holds codes only: never what an item says, which one it was, or whether it was ticked.
"""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Protocol

from app.tci.application.access import AccessGate
from app.tci.application.service import NotVisibleError
from app.tci.domain.context import MemberContext, find_context
from app.tci.domain.governance import TciAction
from app.tci.domain.models import TciDataset
from app.tci.domain.onboarding import (
    MAX_OWN_ITEMS,
    OnboardingPlan,
    OwnItem,
    OwnItemBody,
    build_plan,
    item_ids,
)


class OwnItemLimitError(ValueError):
    """The member already has as many items of their own on this project as are allowed."""


class OnboardingStore(Protocol):
    def own_items(self, actor_id: str, project_id: str) -> tuple[OwnItem, ...]: ...

    def checked(self, actor_id: str, project_id: str) -> frozenset[str]: ...

    def put_own(self, actor_id: str, project_id: str, item: OwnItem, at: datetime) -> None: ...

    def remove_own(self, actor_id: str, project_id: str, item_id: str) -> None: ...

    def set_checked(
        self, actor_id: str, project_id: str, item_id: str, checked: bool, at: datetime
    ) -> None: ...

    def clear(self, actor_id: str, project_id: str) -> None: ...

    def forget_checks(self, actor_id: str, project_id: str, item_ids: frozenset[str]) -> None: ...


class OnboardingService:
    def __init__(
        self,
        dataset: TciDataset,
        gate: AccessGate,
        store: OnboardingStore,
        *,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._dataset = dataset
        self._gate = gate
        self._store = store
        self._now = now

    @property
    def _actor_id(self) -> str:
        return self._gate.actor.actor_id

    def _visible(self, action: TciAction, project_id: str) -> MemberContext:
        ctx = find_context(self._dataset, self._actor_id, project_id)
        if ctx is None:
            self._gate.hidden(action, target_id=project_id)
            raise NotVisibleError(project_id)
        return ctx

    def _build(self, ctx: MemberContext) -> OnboardingPlan:
        pid = ctx.project.project_id
        checked = self._store.checked(self._actor_id, pid)
        plan = build_plan(self._dataset, ctx, self._store.own_items(self._actor_id, pid), checked)
        # A tick on an item that has left the plan (its source was revoked or expired) is
        # forgotten, so the item does not come back already ticked (FR-TCI-05.8).
        gone = checked - item_ids(plan)
        if gone:
            self._store.forget_checks(self._actor_id, pid, gone)
        return plan

    def plan(self, project_id: str) -> OnboardingPlan:
        self._gate.require(TciAction.VIEW_ONBOARDING, target_id=project_id, detail="onboarding")
        return self._build(self._visible(TciAction.VIEW_ONBOARDING, project_id))

    def tick(self, project_id: str, item_id: str, done: bool) -> OnboardingPlan:
        """Tick or untick one item of this member's plan. An id that is not in it is not found."""
        self._gate.require(
            TciAction.EDIT_ONBOARDING, target_id=project_id, detail="onboarding_check"
        )
        ctx = self._visible(TciAction.EDIT_ONBOARDING, project_id)
        if item_id not in item_ids(self._build(ctx)):
            self._gate.hidden(TciAction.EDIT_ONBOARDING, target_id=project_id)
            raise NotVisibleError(item_id)
        self._store.set_checked(self._actor_id, project_id, item_id, done, self._now())
        return self._build(ctx)

    def put_own(self, project_id: str, item_id: str, body: OwnItemBody) -> OnboardingPlan:
        """Add an item of the member's own, or change one they added. The same id twice is one."""
        self._gate.require(
            TciAction.EDIT_ONBOARDING, target_id=project_id, detail="onboarding_own_saved"
        )
        ctx = self._visible(TciAction.EDIT_ONBOARDING, project_id)
        mine = self._store.own_items(self._actor_id, project_id)
        if item_id not in {o.item_id for o in mine} and len(mine) >= MAX_OWN_ITEMS:
            # The refusal is on the trail as a refusal, not only the allowed attempt (FR-TCI-05.5).
            self._gate.hidden(
                TciAction.EDIT_ONBOARDING, target_id=project_id, detail="onboarding_own_limit"
            )
            raise OwnItemLimitError(project_id)
        item = OwnItem(item_id=item_id, phase=body.phase, text=body.text)
        self._store.put_own(self._actor_id, project_id, item, self._now())
        return self._build(ctx)

    def remove_own(self, project_id: str, item_id: str) -> None:
        """Take back an item the member added. Only theirs; nothing to take back is not found."""
        self._gate.require(
            TciAction.EDIT_ONBOARDING, target_id=project_id, detail="onboarding_own_removed"
        )
        self._visible(TciAction.EDIT_ONBOARDING, project_id)
        if item_id not in {o.item_id for o in self._store.own_items(self._actor_id, project_id)}:
            self._gate.hidden(TciAction.EDIT_ONBOARDING, target_id=project_id)
            raise NotVisibleError(item_id)
        self._store.remove_own(self._actor_id, project_id, item_id)

    def reset(self, project_id: str) -> None:
        """Take back every tick and every item of the member's own on this project."""
        self._gate.require(
            TciAction.EDIT_ONBOARDING, target_id=project_id, detail="onboarding_reset"
        )
        self._visible(TciAction.EDIT_ONBOARDING, project_id)
        self._store.clear(self._actor_id, project_id)
