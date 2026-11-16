from collections.abc import Iterable
from typing import Self

from pydantic import model_validator

from app.tste.domain.base import TsteModel
from app.tste.domain.models import (
    AssetRef,
    CapabilityEvidence,
    CapacityWindow,
    Project,
    RoleRequirement,
    SharedPreference,
    SupportOffer,
    SupportRequest,
    Task,
    TstePerson,
)


def _unique(ids: Iterable[str], *, label: str) -> set[str]:
    seen: set[str] = set()
    for value in ids:
        if value in seen:
            raise ValueError(f"duplicate {label}: {value}")
        seen.add(value)
    return seen


class TsteDataset(TsteModel):
    """A self-contained, referentially consistent input set for one analysis."""

    projects: tuple[Project, ...] = ()
    roles: tuple[RoleRequirement, ...] = ()
    tasks: tuple[Task, ...] = ()
    persons: tuple[TstePerson, ...] = ()
    evidence: tuple[CapabilityEvidence, ...] = ()
    capacity: tuple[CapacityWindow, ...] = ()
    preferences: tuple[SharedPreference, ...] = ()
    support_offers: tuple[SupportOffer, ...] = ()
    support_requests: tuple[SupportRequest, ...] = ()
    assets: tuple[AssetRef, ...] = ()

    @model_validator(mode="after")
    def _referential_integrity(self) -> Self:
        project_ids = _unique((p.project_id for p in self.projects), label="project_id")
        role_ids = _unique((r.role_id for r in self.roles), label="role_id")
        task_ids = _unique((t.task_id for t in self.tasks), label="task_id")
        person_ids = _unique((p.person_id for p in self.persons), label="person_id")
        _unique((e.evidence_id for e in self.evidence), label="evidence_id")
        _unique((c.capacity_id for c in self.capacity), label="capacity_id")
        _unique((s.preference_id for s in self.preferences), label="preference_id")
        offer_ids = _unique((o.offer_id for o in self.support_offers), label="offer_id")
        _unique((r.request_id for r in self.support_requests), label="request_id")
        _unique((a.asset_id for a in self.assets), label="asset_id")

        for role in self.roles:
            if role.project_id not in project_ids:
                raise ValueError(f"role {role.role_id}: unknown project_id {role.project_id}")
        for task in self.tasks:
            if task.role_id not in role_ids:
                raise ValueError(f"task {task.task_id}: unknown role_id {task.role_id}")
            if task.reviewer_role_id and task.reviewer_role_id not in role_ids:
                raise ValueError(f"task {task.task_id}: unknown reviewer_role_id")
            for dependency in task.dependency_ids:
                if dependency not in task_ids:
                    raise ValueError(f"task {task.task_id}: unknown dependency {dependency}")
        referenced_person_ids = (
            *(e.person_id for e in self.evidence),
            *(c.person_id for c in self.capacity),
            *(p.person_id for p in self.preferences),
        )
        for person_id in referenced_person_ids:
            if person_id not in person_ids:
                raise ValueError(f"unknown person_id {person_id}")
        for offer in self.support_offers:
            if offer.expert_person_id not in person_ids:
                raise ValueError(f"offer {offer.offer_id}: unknown expert_person_id")
        for request in self.support_requests:
            if request.offer_id not in offer_ids:
                raise ValueError(f"request {request.request_id}: unknown offer_id")
            if request.role_id not in role_ids:
                raise ValueError(f"request {request.request_id}: unknown role_id")
        return self
