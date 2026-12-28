"""Review cycles (ADR-024): make a new version, read one, and say which parts are open."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Protocol

from app.tste.application.scenario_service import ScenarioService
from app.tste.domain.governance import Actor
from app.tste.domain.personal import StoredSupportRequest
from app.tste.domain.review_cycle import (
    ReviewCycleInput,
    ReviewCycleVersion,
    ReviewCycleView,
    next_version,
    open_parts,
    support_slots,
    view_cycle,
)


class UnknownCycleError(LookupError):
    """No such cycle in this dataset, or no such version of it."""


class ReviewCycleStore(Protocol):
    def list_versions(self, dataset_id: str, cycle_id: str) -> tuple[ReviewCycleVersion, ...]: ...

    def append(self, version: ReviewCycleVersion) -> None:
        """Save a new version. Raises StaleWriteError if that version number already exists."""
        ...


class SupportRequestSource(Protocol):
    def list_requests(self, dataset_id: str) -> tuple[StoredSupportRequest, ...]: ...


class ReviewCycleService:
    def __init__(
        self,
        scenarios: ScenarioService,
        store: ReviewCycleStore,
        requests: SupportRequestSource,
        *,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._scenarios = scenarios
        self._store = store
        self._requests = requests
        self._now = now

    def create(self, dataset_id: str, actor: Actor, data: ReviewCycleInput) -> ReviewCycleView:
        self._scenarios.current_dataset(dataset_id)  # the dataset must exist
        versions = self._store.list_versions(dataset_id, data.cycle_id)
        latest = max(versions, key=lambda v: v.scope.version) if versions else None
        made = next_version(latest, data, dataset_id=dataset_id, role=actor.role, now=self._now())
        self._store.append(made)
        return self._view(dataset_id, made, (*versions, made))

    def get(self, dataset_id: str, cycle_id: str, revision: int | None = None) -> ReviewCycleView:
        self._scenarios.current_dataset(dataset_id)
        versions = self._store.list_versions(dataset_id, cycle_id)
        if not versions:
            raise UnknownCycleError(cycle_id)
        if revision is None:
            chosen = max(versions, key=lambda v: v.scope.version)
        else:
            found = [v for v in versions if v.scope.version == revision]
            if not found:
                raise UnknownCycleError(cycle_id)
            chosen = found[0]
        return self._view(dataset_id, chosen, versions)

    def open_parts(self, dataset_id: str, cycle_id: str) -> frozenset[str] | None:
        versions = self._store.list_versions(dataset_id, cycle_id)
        if not versions:
            return None
        return open_parts(max(versions, key=lambda v: v.scope.version))

    def _view(
        self,
        dataset_id: str,
        version: ReviewCycleVersion,
        history: tuple[ReviewCycleVersion, ...],
    ) -> ReviewCycleView:
        _, dataset, _ = self._scenarios.current_dataset(dataset_id)
        experts = {o.offer_id: o.expert_person_id for o in dataset.support_offers}
        support = support_slots(
            version, self._requests.list_requests(dataset_id), experts, self._now()
        )
        return view_cycle(version, history, support)
