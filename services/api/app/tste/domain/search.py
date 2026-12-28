"""Bounded, deterministic team search (ADR-012). No optimality is claimed.

Roles are filled by depth-first search with fail-first ordering and capacity pruning. Options
are tried in the order given by a weight vector per purpose; ties are broken with a seeded RNG,
so the same snapshot and seed always explore the same teams.
"""

import random
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date
from typing import Protocol

from app.tste.domain.constraints import assess_candidate, qualified_skill_offers
from app.tste.domain.dataset import TsteDataset
from app.tste.domain.models import RoleRequirement
from app.tste.domain.scenario import SearchConfig


@dataclass(frozen=True)
class Option:
    role_id: str
    person_id: str
    is_stretch: bool
    pending_skills: int
    available_hours: float


@dataclass(frozen=True)
class WeightVector:
    name: str
    pending: float
    stretch: float
    load: float
    location: float
    multirole: float
    skip: float = 6.0


VECTORS = (
    WeightVector("delivery", pending=3, stretch=4, load=0.5, location=1, multirole=0.5),
    WeightVector("balanced", pending=1, stretch=2, load=3, location=2, multirole=3),
    WeightVector("growth", pending=1, stretch=-3, load=1, location=1, multirole=1),
)

# Extra directions for S4 and S5 only (ADR-025). They run after, and apart from, the three above,
# with their own node budget, so the S1-S3 candidates and choices never change.
# S4 leans towards supported Stretch (support from outside the team); S5 towards spreading roles
# over more people, which leaves stand-ins with room to take over.
EXTENDED_VECTORS = (
    WeightVector("opportunity", pending=0, stretch=-4, load=1, location=1, multirole=1),
    WeightVector("resilience", pending=1, stretch=2, load=2, location=1, multirole=4),
)


@dataclass(frozen=True)
class SearchProblem:
    dataset: TsteDataset
    as_of: date
    options: dict[str, list[Option]]
    person_locations: dict[str, str]
    required_roles: frozenset[str] = frozenset()


@dataclass(frozen=True)
class SearchOutcome:
    teams: list[tuple[Option, ...]]
    nodes_examined: int
    exhausted: bool
    timed_out: bool


class ScenarioSearch(Protocol):
    def search(
        self, problem: SearchProblem, config: SearchConfig, clock: Callable[[], float]
    ) -> SearchOutcome: ...


def derive_options(dataset: TsteDataset, as_of: date) -> dict[str, list[Option]]:
    """Per role, every person who passes the necessary conditions, plain or as supported Stretch."""
    options: dict[str, list[Option]] = {}
    for role in sorted(dataset.roles, key=lambda r: r.role_id):
        found: list[Option] = []
        for person in sorted(dataset.persons, key=lambda p: p.person_id):
            fit = assess_candidate(dataset, role.role_id, person.person_id, as_of)
            if not (fit.scope_ok and fit.capacity_ok):
                continue
            if fit.plain_viable:
                found.append(
                    Option(
                        role.role_id,
                        person.person_id,
                        False,
                        fit.pending_skill_count,
                        fit.available_hours,
                    )
                )
            if (
                role.allows_stretch
                and fit.stretch_consent_ok
                and _has_support(dataset, as_of, role, person.person_id, fit.stretch_skill_ids)
            ):
                found.append(
                    Option(
                        role.role_id,
                        person.person_id,
                        True,
                        fit.pending_skill_count,
                        fit.available_hours,
                    )
                )
        options[role.role_id] = found
    return options


def constrain_options(
    options: dict[str, list[Option]], config: SearchConfig
) -> tuple[dict[str, list[Option]], frozenset[str]]:
    """Apply human-set criteria: required verification, pins and exclusions."""
    pins = {pin.role_id: pin.person_id for pin in config.pins}
    narrowed: dict[str, list[Option]] = {}
    for role_id, role_options in options.items():
        kept = role_options
        if config.policy.verified_only:
            kept = [o for o in kept if o.pending_skills == 0 and not o.is_stretch]
        kept = [
            o
            for o in kept
            if not any(
                e.person_id == o.person_id and e.role_id in (None, o.role_id)
                for e in config.exclusions
            )
        ]
        if role_id in pins:
            kept = [o for o in kept if o.person_id == pins[role_id]]
        narrowed[role_id] = kept
    return narrowed, frozenset(pins)


def _has_support(
    dataset: TsteDataset,
    as_of: date,
    role: RoleRequirement,
    person_id: str,
    skill_ids: tuple[str, ...],
) -> bool:
    levels = {s.skill_id: s.min_evidence_level for s in role.required_skills}
    return all(
        any(
            offer.expert_person_id != person_id
            for offer in qualified_skill_offers(dataset, as_of, skill_id, levels[skill_id])
        )
        for skill_id in skill_ids
    )


def person_locations(dataset: TsteDataset) -> dict[str, str]:
    locations: dict[str, str] = {}
    for window in sorted(dataset.capacity, key=lambda c: c.capacity_id):
        locations.setdefault(window.person_id, window.work_context.location)
    return locations


class BoundedDfsSearch:
    def __init__(self, vectors: tuple[WeightVector, ...] = VECTORS) -> None:
        self.vectors = vectors

    def search(
        self,
        problem: SearchProblem,
        config: SearchConfig,
        clock: Callable[[], float] = time.monotonic,
    ) -> SearchOutcome:
        roles = {r.role_id: r for r in problem.dataset.roles}
        order = sorted(
            roles.values(),
            key=lambda r: (not r.is_critical, len(problem.options[r.role_id]), r.role_id),
        )
        deadline = clock() + config.time_limit_seconds
        per_vector = max(1, config.node_budget // len(self.vectors))
        teams: list[tuple[Option, ...]] = []
        total_nodes = 0
        exhausted = True
        timed_out = False

        policy = config.policy
        for base_vector in self.vectors:
            vector = replace(
                base_vector,
                pending=base_vector.pending * policy.pending_weight,
                stretch=base_vector.stretch * policy.stretch_weight,
                load=base_vector.load * policy.load_weight,
                location=base_vector.location * policy.location_weight,
                multirole=base_vector.multirole * policy.multirole_weight,
            )
            rng = random.Random(f"{config.seed}:{vector.name}")
            found, nodes, complete, cut = self._run(
                problem,
                order,
                vector,
                rng,
                per_vector,
                config.solutions_per_vector,
                clock,
                deadline,
                policy.max_peak_utilization,
            )
            teams.extend(found)
            total_nodes += nodes
            exhausted = exhausted and complete
            timed_out = timed_out or cut
            if timed_out:
                break
        return SearchOutcome(teams, total_nodes, exhausted and not timed_out, timed_out)

    def _run(
        self,
        problem: SearchProblem,
        order: list[RoleRequirement],
        vector: WeightVector,
        rng: random.Random,
        node_budget: int,
        max_solutions: int,
        clock: Callable[[], float],
        deadline: float,
        max_utilization: float | None = None,
    ) -> tuple[list[tuple[Option, ...]], int, bool, bool]:
        assigned: dict[str, Option] = {}
        by_person: dict[str, list[str]] = {}
        roles = {r.role_id: r for r in problem.dataset.roles}
        solutions: list[tuple[Option, ...]] = []
        state = {"nodes": 0, "stopped": False, "timed_out": False}

        def utilization(option: Option) -> float | None:
            mine = [*by_person.get(option.person_id, []), option.role_id]
            for role_id in mine:
                role = roles[role_id]
                concurrent = sum(
                    roles[other].capacity_hours_per_week
                    for other in mine
                    if roles[other].period.overlaps(role.period)
                )
                limit = (
                    option.available_hours
                    if role_id == option.role_id
                    else assigned[role_id].available_hours
                )
                if concurrent > limit:
                    return None
                if max_utilization is not None and limit and concurrent / limit > max_utilization:
                    return None
            role = roles[option.role_id]
            concurrent = sum(
                roles[o].capacity_hours_per_week
                for o in mine
                if roles[o].period.overlaps(role.period)
            )
            return concurrent / option.available_hours if option.available_hours else 1.0

        def go(index: int) -> None:
            if state["stopped"]:
                return
            if index == len(order):
                solutions.append(tuple(assigned[r.role_id] for r in order if r.role_id in assigned))
                if len(solutions) >= max_solutions:
                    state["stopped"] = True
                return
            role = order[index]
            team_locations = {problem.person_locations.get(o.person_id) for o in assigned.values()}
            ranked: list[tuple[float, float, Option | None]] = []
            for option in problem.options[role.role_id]:
                util = utilization(option)
                if util is None:
                    continue
                cost = (
                    vector.pending * option.pending_skills
                    + (vector.stretch if option.is_stretch else 0.0)
                    + vector.load * util
                    + vector.location
                    * (
                        1.0
                        if team_locations
                        and problem.person_locations.get(option.person_id) not in team_locations
                        else 0.0
                    )
                    + vector.multirole * len(by_person.get(option.person_id, []))
                )
                ranked.append((cost, rng.random(), option))
            if not role.is_critical and role.role_id not in problem.required_roles:
                ranked.append((vector.skip, rng.random(), None))
            ranked.sort(key=lambda item: (item[0], item[1]))
            for _, _, choice in ranked:
                state["nodes"] += 1
                if state["nodes"] > node_budget:
                    state["stopped"] = True
                    return
                if clock() > deadline:
                    state["stopped"] = state["timed_out"] = True
                    return
                if choice is None:
                    go(index + 1)
                else:
                    assigned[role.role_id] = choice
                    by_person.setdefault(choice.person_id, []).append(role.role_id)
                    go(index + 1)
                    by_person[choice.person_id].pop()
                    del assigned[role.role_id]
                if state["stopped"]:
                    return

        go(0)
        complete = not state["stopped"]
        return solutions, state["nodes"], complete, bool(state["timed_out"])
