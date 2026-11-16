from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from typing import Protocol
from uuid import UUID

from app.domain.entities import CommunityMembership, Person
from app.domain.enums import HireType, RelationshipState
from app.domain.ramp_engine import (
    PHASE_LABELS,
    NetworkRampPhase,
    RampCandidate,
    RampEngine,
)
from app.domain.relationships import RelationshipProfile

_ACTIVE_STATES = frozenset({RelationshipState.ACTIVE, RelationshipState.CLOSE})
_MEANINGFUL_STATES = frozenset(
    {
        RelationshipState.ACTIVE,
        RelationshipState.CLOSE,
        RelationshipState.WEAK,
        RelationshipState.DORMANT,
        RelationshipState.RECONNECTED,
    }
)


@dataclass(frozen=True, slots=True)
class RampRecommendation:
    person: Person
    score: int
    reason_codes: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class NetworkRampResult:
    eligible: bool
    phase: NetworkRampPhase | None
    phase_label: str | None
    recommendations: tuple[RampRecommendation, ...]
    insight: str | None


_NOT_ELIGIBLE = NetworkRampResult(
    eligible=False,
    phase=None,
    phase_label=None,
    recommendations=(),
    insight=None,
)


class NetworkRampFactReader(Protocol):
    def get_person(self, person_id: UUID) -> Person | None: ...
    def list_people(self) -> tuple[Person, ...]: ...
    def list_community_memberships(self) -> tuple[CommunityMembership, ...]: ...


class NetworkRampProfileReader(Protocol):
    def list_profiles_for(self, person_id: UUID) -> tuple[RelationshipProfile, ...]: ...
    def list_all(self) -> tuple[RelationshipProfile, ...]: ...


class NetworkRampQueryService:
    def __init__(
        self,
        fact_reader: NetworkRampFactReader,
        profile_reader: NetworkRampProfileReader,
    ) -> None:
        self._fact_reader = fact_reader
        self._profile_reader = profile_reader
        self._engine = RampEngine()

    def get_network_ramp(
        self,
        current_person_id: UUID,
        *,
        reference_date: date | None = None,
    ) -> NetworkRampResult:
        ref = reference_date or date.today()

        person = self._fact_reader.get_person(current_person_id)
        if person is None:
            return _NOT_ELIGIBLE

        if person.hire_type not in (HireType.GRADUATE, HireType.EXPERIENCED):
            return _NOT_ELIGIBLE

        my_profiles = self._profile_reader.list_profiles_for(current_person_id)
        active_count = sum(1 for p in my_profiles if p.state in _ACTIVE_STATES)

        phase = self._engine.determine_phase(person, active_count, reference_date=ref)
        if phase is None:
            return _NOT_ELIGIBLE

        meaningful_peer_ids = {
            _other_id(p, current_person_id)
            for p in my_profiles
            if p.state in _MEANINGFUL_STATES
        }

        all_people = self._fact_reader.list_people()
        candidates = [
            p
            for p in all_people
            if p.id != current_person_id and p.id not in meaningful_peer_ids
        ]

        memberships = self._fact_reader.list_community_memberships()
        communities_by_person: dict[UUID, set[UUID]] = defaultdict(set)
        for m in memberships:
            communities_by_person[m.person_id].add(m.community_id)
        frozen_communities: dict[UUID, frozenset[UUID]] = {
            pid: frozenset(coms) for pid, coms in communities_by_person.items()
        }

        all_profiles = self._profile_reader.list_all()
        active_close_counts: dict[UUID, int] = defaultdict(int)
        for p in all_profiles:
            if p.state in _ACTIVE_STATES:
                active_close_counts[p.pair.person_a_id] += 1
                active_close_counts[p.pair.person_b_id] += 1

        raw_candidates = self._engine.score_ramp_candidates(
            person,
            candidates,
            frozen_communities,
            dict(active_close_counts),
        )

        person_by_id = {p.id: p for p in all_people}
        recommendations = tuple(
            _enrich(c, person_by_id)
            for c in raw_candidates
            if c.person_id in person_by_id
        )

        return NetworkRampResult(
            eligible=True,
            phase=phase,
            phase_label=PHASE_LABELS[phase],
            recommendations=recommendations,
            insight=self._engine.build_insight(phase),
        )


def _other_id(profile: RelationshipProfile, person_id: UUID) -> UUID:
    return (
        profile.pair.person_b_id
        if profile.pair.person_a_id == person_id
        else profile.pair.person_a_id
    )


def _enrich(candidate: RampCandidate, person_by_id: dict[UUID, Person]) -> RampRecommendation:
    return RampRecommendation(
        person=person_by_id[candidate.person_id],
        score=candidate.score,
        reason_codes=candidate.reason_codes,
    )
