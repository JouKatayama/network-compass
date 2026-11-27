from app.tste.application.scenario_service import ScenarioService
from app.tste.domain.capability_diff import ProjectionDiff, diff_projections
from app.tste.domain.capability_graph import GraphProjection, build_projection
from app.tste.domain.capability_plan import ComplementPlan, plan_complements
from app.tste.domain.skill_map import SKILL_MAP_V1, SkillDictionary


class UnknownScenarioError(LookupError):
    pass


class DatasetMismatchError(ValueError):
    """Two runs of different datasets have different roles; they cannot be compared."""


class CapabilityGraphService:
    """Reads a stored run and projects one scenario. Nothing is written."""

    def __init__(
        self, scenarios: ScenarioService, dictionary: SkillDictionary = SKILL_MAP_V1
    ) -> None:
        self._scenarios = scenarios
        self._dictionary = dictionary

    def diff(
        self, from_run_id: str, from_scenario_id: str, to_run_id: str, to_scenario_id: str
    ) -> ProjectionDiff:
        if (
            self._scenarios.get_run(from_run_id).dataset_id
            != self._scenarios.get_run(to_run_id).dataset_id
        ):
            raise DatasetMismatchError(to_run_id)
        return diff_projections(
            self.projection(from_run_id, from_scenario_id),
            self.projection(to_run_id, to_scenario_id),
        )

    def complements(self, run_id: str, scenario_id: str) -> ComplementPlan:
        stored = self._scenarios.get_run(run_id)
        ids = [s.scenario_id for s in stored.run.scenarios]
        if scenario_id not in ids:
            raise UnknownScenarioError(scenario_id)
        graphs = {sid: self.projection(run_id, sid) for sid in ids}
        return plan_complements(graphs[scenario_id], list(graphs.values()))

    def projection(self, run_id: str, scenario_id: str) -> GraphProjection:
        stored = self._scenarios.get_run(run_id)
        scenario = next((s for s in stored.run.scenarios if s.scenario_id == scenario_id), None)
        if scenario is None:
            raise UnknownScenarioError(scenario_id)
        entry, dataset = self._scenarios.dataset_for_run(stored)
        return build_projection(
            dataset=dataset,
            scenario=scenario,
            as_of=entry.as_of,
            run_id=stored.run_id,
            snapshot_hash=stored.run.metadata.snapshot_hash,
            rules_version=stored.run.metadata.rules_version,
            dictionary=self._dictionary,
        )
