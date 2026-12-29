from app.tste.application.capability_service import UnknownScenarioError
from app.tste.application.scenario_service import ScenarioService
from app.tste.domain.capacity_plan import CapacityPlan, capacity_plan
from app.tste.domain.dataset import TsteDataset
from app.tste.domain.models import Period


class CapacityPlanService:
    """Reads a stored run and lays one scenario's weeks against permitted hours (UI-29).

    Read-only: nothing is written, and nothing here places anyone.
    """

    def __init__(self, scenarios: ScenarioService) -> None:
        self._scenarios = scenarios

    def plan(self, run_id: str, scenario_id: str) -> CapacityPlan:
        stored = self._scenarios.get_run(run_id)
        scenario = next((s for s in stored.run.scenarios if s.scenario_id == scenario_id), None)
        if scenario is None:
            raise UnknownScenarioError(scenario_id)
        _, dataset = self._scenarios.dataset_for_run(stored)
        return capacity_plan(dataset, scenario, _span(dataset, stored.project.period))


def _span(dataset: TsteDataset, run_period: Period) -> Period:
    """Every project and role of the dataset, not only the first project (FR-TSTE-08.6).

    The weeks still stop at MAX_WEEKS, as before.
    """
    periods = [
        run_period,
        *(p.period for p in dataset.projects),
        *(r.period for r in dataset.roles),
    ]
    return Period(start=min(p.start for p in periods), end=max(p.end for p in periods))
