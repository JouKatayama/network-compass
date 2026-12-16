"""The member's own Growth Studio profile. Each call is authorised and logged before any read.

Every store call names the member, and only the member: there is no call that reads another
person's profile, and none that reads all of them. The audit holds codes only, never what was
written.
"""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Protocol

from app.growth.application.access import AccessGate
from app.growth.domain.governance import GrowthAction
from app.growth.domain.profile import GrowthExport, GrowthProfile, GrowthView, ProfileBody


class ProfileStore(Protocol):
    def get(self, actor_id: str) -> GrowthProfile | None: ...

    def put(self, actor_id: str, profile: GrowthProfile) -> None: ...

    def remove(self, actor_id: str) -> bool: ...


class GrowthService:
    def __init__(
        self,
        gate: AccessGate,
        store: ProfileStore,
        *,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._gate = gate
        self._store = store
        self._now = now

    @property
    def _actor_id(self) -> str:
        return self._gate.actor.actor_id

    def view(self) -> GrowthView:
        self._gate.require(GrowthAction.VIEW_OWN, detail="growth_view")
        return GrowthView(profile=self._store.get(self._actor_id))

    def save(self, body: ProfileBody) -> GrowthProfile:
        """Write the member's profile: the first time creates it, later times replace it."""
        self._gate.require(GrowthAction.WRITE_OWN, detail="growth_saved")
        at = self._now()
        current = self._store.get(self._actor_id)
        profile = GrowthProfile(
            **body.model_dump(),
            created_at=at if current is None else current.created_at,
            updated_at=at,
        )
        self._store.put(self._actor_id, profile)
        return profile

    def delete(self) -> None:
        """Remove the profile. Asking again, with nothing there, is not an error."""
        self._gate.require(GrowthAction.DELETE_OWN, detail="growth_removed")
        self._store.remove(self._actor_id)

    def export(self) -> GrowthExport:
        """Everything the member has written, in one document the member can keep."""
        self._gate.require(GrowthAction.EXPORT_OWN, detail="growth_export")
        return GrowthExport(exported_at=self._now(), profile=self._store.get(self._actor_id))
