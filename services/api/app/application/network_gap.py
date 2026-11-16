from __future__ import annotations

from typing import Protocol
from uuid import UUID

from app.domain.entities import OrganizationUnit, Person
from app.domain.network_gap_engine import NetworkGapEngine, NetworkGapReport
from app.domain.relationships import RelationshipProfile


class NetworkGapFactReader(Protocol):
    def list_people(self) -> tuple[Person, ...]: ...
    def list_organization_units(self) -> tuple[OrganizationUnit, ...]: ...


class NetworkGapProfileReader(Protocol):
    def list_all(self) -> tuple[RelationshipProfile, ...]: ...


class NetworkGapQueryService:
    def __init__(
        self,
        fact_reader: NetworkGapFactReader,
        profile_reader: NetworkGapProfileReader,
    ) -> None:
        self._fact_reader = fact_reader
        self._profile_reader = profile_reader
        self._engine = NetworkGapEngine()

    def get_gaps(self, current_person_id: UUID) -> NetworkGapReport:
        return self._engine.analyze(
            current_person_id=current_person_id,
            people=self._fact_reader.list_people(),
            org_units=self._fact_reader.list_organization_units(),
            profiles=self._profile_reader.list_all(),
        )
