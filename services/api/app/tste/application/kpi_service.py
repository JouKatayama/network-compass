from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Protocol

from app.tste.application.catalog import DEFAULT_CATALOG, CatalogEntry
from app.tste.application.scenario_service import UnknownDatasetError
from app.tste.application.views import StoredRun
from app.tste.domain.decision import DecisionRecord
from app.tste.domain.kpi import (
    KpiOverview,
    computed_indicators,
    not_measured_indicators,
    recorded_indicators,
)
from app.tste.domain.personal import StoredSupportRequest


class RunIndex(Protocol):
    def latest_for_dataset(self, dataset_id: str) -> StoredRun | None: ...

    def created_times(self, dataset_id: str) -> dict[str, datetime]: ...


class DecisionLog(Protocol):
    def list_all(self) -> tuple[DecisionRecord, ...]: ...


class RequestLog(Protocol):
    def list_requests(self, dataset_id: str) -> tuple[StoredSupportRequest, ...]: ...


class KpiService:
    """Aggregates only: no person, role or scenario detail is read into the result."""

    def __init__(
        self,
        runs: RunIndex,
        decisions: DecisionLog,
        requests: RequestLog,
        catalog: Mapping[str, CatalogEntry] | None = None,
        *,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._runs = runs
        self._decisions = decisions
        self._requests = requests
        self._catalog = catalog if catalog is not None else DEFAULT_CATALOG
        self._now = now

    def overview(self, dataset_id: str) -> KpiOverview:
        if dataset_id not in self._catalog:
            raise UnknownDatasetError(dataset_id)
        latest = self._runs.latest_for_dataset(dataset_id)
        run_created = self._runs.created_times(dataset_id)
        indicators = (
            *computed_indicators(latest.run if latest else None),
            *recorded_indicators(
                run_created,
                self._decisions.list_all(),
                self._requests.list_requests(dataset_id),
            ),
            *not_measured_indicators(),
        )
        return KpiOverview(
            dataset_id=dataset_id,
            generated_at=self._now(),
            based_on_run_id=latest.run_id if latest else None,
            based_on_run_at=latest.created_at if latest else None,
            runs_recorded=len(run_created),
            indicators=indicators,
        )
