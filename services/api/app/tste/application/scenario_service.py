from collections.abc import Callable
from datetime import UTC, datetime
from typing import Protocol
from uuid import uuid4

from app.tste.application.catalog import DEFAULT_CATALOG, CatalogEntry
from app.tste.application.views import (
    AssetLabel,
    DatasetSummary,
    OfferLabel,
    PersonLabel,
    ProjectOverview,
    RecomputeRequest,
    RecomputeResult,
    RoleLabel,
    RunRequest,
    StoredRun,
)
from app.tste.domain.assets import AssetAvailability, availability
from app.tste.domain.dataset import TsteDataset
from app.tste.domain.diff import diff_runs
from app.tste.domain.edit import TeamEditResult, evaluate_team
from app.tste.domain.generate import generate_scenarios
from app.tste.domain.io import dataset_to_json, evidence_to_csv, roles_to_csv
from app.tste.domain.personal import PersonInputs, apply_person_inputs, redact_for_snapshot
from app.tste.domain.proposal import Assignment, TeamProposal
from app.tste.domain.replan import ReplanEvent, apply_events, compute_impact
from app.tste.domain.scenario import ObjectivePolicy, SearchConfig

EXPORT_FORMATS = ("json", "roles_csv", "evidence_csv")


class UnknownDatasetError(LookupError):
    pass


class UnknownRunError(LookupError):
    pass


class UnknownExportFormatError(ValueError):
    pass


class InputSource(Protocol):
    def load_inputs(self, dataset_id: str) -> PersonInputs: ...


class RunStore(Protocol):
    def save(self, stored: StoredRun) -> None: ...

    def get(self, run_id: str) -> StoredRun | None: ...


class ScenarioService:
    """Orchestrates the pure domain. Shadow Mode: nothing here writes to HR/Staffing systems."""

    def __init__(
        self,
        store: RunStore,
        catalog: dict[str, CatalogEntry] | None = None,
        inputs: InputSource | None = None,
        *,
        realign_enabled: bool = False,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        new_id: Callable[[], str] = lambda: f"run-{uuid4().hex}",
    ) -> None:
        self._store = store
        self._catalog = catalog if catalog is not None else DEFAULT_CATALOG
        self._inputs = inputs
        self._realign = realign_enabled
        self._now = now
        self._new_id = new_id

    def _entry(self, dataset_id: str) -> CatalogEntry:
        try:
            return self._catalog[dataset_id]
        except KeyError:
            raise UnknownDatasetError(dataset_id) from None

    def _current_inputs(self, dataset_id: str) -> PersonInputs:
        return self._inputs.load_inputs(dataset_id) if self._inputs else PersonInputs()

    def current_dataset(self, dataset_id: str) -> tuple[CatalogEntry, TsteDataset, PersonInputs]:
        """The base dataset with what people have declared so far layered on top."""
        entry = self._entry(dataset_id)
        inputs = self._current_inputs(dataset_id)
        return entry, apply_person_inputs(entry.build(), inputs), inputs

    @staticmethod
    def _summary(entry: CatalogEntry, dataset: TsteDataset) -> DatasetSummary:
        return DatasetSummary(
            dataset_id=entry.dataset_id,
            name=entry.name,
            description=entry.description,
            as_of=entry.as_of,
            project_count=len(dataset.projects),
            role_count=len(dataset.roles),
            person_count=len(dataset.persons),
        )

    def list_datasets(self) -> tuple[DatasetSummary, ...]:
        return tuple(self._summary(e, e.build()) for e in self._catalog.values())

    def overview(self, dataset_id: str) -> ProjectOverview:
        entry, dataset, _ = self.current_dataset(dataset_id)
        return ProjectOverview(
            dataset=self._summary(entry, dataset),
            projects=dataset.projects,
            roles=dataset.roles,
            tasks=dataset.tasks,
        )

    def export(self, dataset_id: str, export_format: str) -> tuple[str, str]:
        """Return (filename, text). Only job-related data; no preferences are exported."""
        entry, dataset, _ = self.current_dataset(dataset_id)
        if export_format == "json":
            # Person-disclosed preferences are never exported (HC-T6): they stay with the person.
            return f"{dataset_id}.json", dataset_to_json(
                dataset.model_copy(
                    update={
                        "preferences": (),
                        # Only assets that may be used leave the system (ADR-013).
                        "assets": tuple(
                            a
                            for a in dataset.assets
                            if availability(a, entry.as_of) is AssetAvailability.USABLE
                        ),
                    }
                )
            )
        if export_format == "roles_csv":
            return f"{dataset_id}-roles.csv", roles_to_csv(dataset.roles)
        if export_format == "evidence_csv":
            return f"{dataset_id}-evidence.csv", evidence_to_csv(dataset.evidence)
        raise UnknownExportFormatError(export_format)

    def _build_run(
        self,
        entry: CatalogEntry,
        dataset: TsteDataset,
        config: SearchConfig,
        events: tuple[ReplanEvent, ...],
        parent_run_id: str | None,
        inputs: PersonInputs,
    ) -> StoredRun:
        run = generate_scenarios(
            dataset,
            entry.as_of,
            config,
            current_team=entry.current_team,
            realign=self._realign,
            extended=self._realign,
        )
        used_offer_ids = {r.offer_id for s in run.scenarios for r in s.support_plan}
        used_offer_ids |= {r.offer_id for r in dataset.support_requests}
        stored = StoredRun(
            run_id=self._new_id(),
            dataset_id=entry.dataset_id,
            created_at=self._now(),
            project=dataset.projects[0],
            people=tuple(
                PersonLabel(
                    person_id=p.person_id, pseudonym=p.pseudonym, current_role=p.current_role
                )
                for p in dataset.persons
            ),
            roles=tuple(
                RoleLabel(
                    role_id=r.role_id,
                    project_id=r.project_id,
                    title=r.title,
                    capacity_hours_per_week=r.capacity_hours_per_week,
                    is_critical=r.is_critical,
                )
                for r in dataset.roles
            ),
            offers=tuple(
                OfferLabel(
                    offer_id=o.offer_id,
                    expert_person_id=o.expert_person_id,
                    skill_ids=o.skill_ids,
                    support_type=o.support_type,
                )
                for o in dataset.support_offers
                if o.offer_id in used_offer_ids
            ),
            assets=tuple(
                AssetLabel(asset_id=a.asset_id, name=a.name, kind=a.kind)
                for a in dataset.assets
                if availability(a, entry.as_of) is not AssetAvailability.BLOCKED
            ),
            run=run,
            parent_run_id=parent_run_id,
            applied_events=events,
            config=config,
            person_inputs=redact_for_snapshot(inputs),
        )
        self._store.save(stored)
        return stored

    def run(self, dataset_id: str, request: RunRequest | None = None) -> StoredRun:
        request = request or RunRequest()
        entry = self._entry(dataset_id)
        config = SearchConfig(
            seed=request.seed,
            policy=request.policy or ObjectivePolicy(),
            pins=request.pins,
            exclusions=request.exclusions,
            keep_team_fixed=request.keep_team_fixed,
        )
        entry, dataset, inputs = self.current_dataset(dataset_id)
        return self._build_run(entry, dataset, config, (), None, inputs)

    def _dataset_of(self, stored: StoredRun) -> tuple[CatalogEntry, TsteDataset]:
        entry = self._entry(stored.dataset_id)
        layered = apply_person_inputs(entry.build(), stored.person_inputs)
        return entry, apply_events(layered, stored.applied_events, entry.as_of)

    def dataset_for_run(self, stored: StoredRun) -> tuple[CatalogEntry, TsteDataset]:
        """The dataset exactly as that run saw it (inputs and events applied)."""
        return self._dataset_of(stored)

    def recompute(self, base_run_id: str, request: RecomputeRequest) -> RecomputeResult:
        """Re-run after changing settings and/or applying events; report the difference."""
        base = self.get_run(base_run_id)
        entry, dataset_before = self._dataset_of(base)
        events = (*base.applied_events, *request.events)
        # The new run sees what people have declared by now, so a withdrawal shows up in the diff.
        _, current, inputs = self.current_dataset(base.dataset_id)
        dataset_after = apply_events(current, events, entry.as_of)
        config = base.config.model_copy(
            update={
                "seed": base.config.seed if request.seed is None else request.seed,
                "policy": request.policy or base.config.policy,
                "pins": base.config.pins if request.pins is None else request.pins,
                "keep_team_fixed": (
                    base.config.keep_team_fixed
                    if request.keep_team_fixed is None
                    else request.keep_team_fixed
                ),
                "exclusions": (
                    base.config.exclusions if request.exclusions is None else request.exclusions
                ),
            }
        )
        after = self._build_run(entry, dataset_after, config, events, base.run_id, inputs)
        impact = (
            compute_impact(
                dataset_before, dataset_after, entry.current_team, request.events, entry.as_of
            )
            if request.events
            else None
        )
        return RecomputeResult(
            base_run_id=base.run_id,
            after=after,
            diff=diff_runs(base.run, after.run),
            impact=impact,
        )

    def evaluate_team(self, run_id: str, assignments: tuple[Assignment, ...]) -> TeamEditResult:
        """Live check of a manually edited team. Nothing is saved or confirmed."""
        stored = self.get_run(run_id)
        entry, dataset = self._dataset_of(stored)
        return evaluate_team(dataset, TeamProposal(assignments=assignments), entry.as_of)

    def get_run(self, run_id: str) -> StoredRun:
        stored = self._store.get(run_id)
        if stored is None:
            raise UnknownRunError(run_id)
        return stored
