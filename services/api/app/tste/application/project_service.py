from typing import Protocol

from app.tste.application.scenario_service import ScenarioService
from app.tste.application.views import ProjectOverview
from app.tste.domain.models import RoleRequirement
from app.tste.domain.role_cards import RoleCardInput, build_role_card


class UnknownRoleError(LookupError):
    pass


class RoleCardStore(Protocol):
    def save_role_card(self, dataset_id: str, role: RoleRequirement) -> None: ...


class ProjectService:
    """Edits to a project's Role Cards. A run keeps the cards it was made with (snapshot)."""

    def __init__(self, scenarios: ScenarioService, store: RoleCardStore) -> None:
        self._scenarios = scenarios
        self._store = store

    def edit_role(self, dataset_id: str, role_id: str, data: RoleCardInput) -> ProjectOverview:
        _, dataset, _ = self._scenarios.current_dataset(dataset_id)
        existing = next((r for r in dataset.roles if r.role_id == role_id), None)
        if existing is None:
            raise UnknownRoleError(role_id)
        known = {s.skill_id for r in dataset.roles for s in r.required_skills}
        known |= {e.skill_id for e in dataset.evidence}
        unknown = [s.skill_id for s in data.required_skills if s.skill_id not in known]
        if unknown:
            raise ValueError(f"unknown skill: {unknown[0]}")
        self._store.save_role_card(dataset_id, build_role_card(existing, data))
        return self._scenarios.overview(dataset_id)
