from __future__ import annotations

from typing import Protocol
from uuid import UUID

from app.application.network_gap import (
    NetworkGapFactReader,
    NetworkGapProfileReader,
    NetworkGapQueryService,
)
from app.domain.entities import PersonSkill
from app.domain.insights import Insight, build_insights


class InsightsFactReader(NetworkGapFactReader, Protocol):
    def list_person_skills_for(self, person_id: UUID) -> tuple[PersonSkill, ...]: ...


class InsightsQueryService:
    """Reads only the current person's own records. Nothing is written."""

    def __init__(
        self, fact_reader: InsightsFactReader, profile_reader: NetworkGapProfileReader
    ) -> None:
        self._fact_reader = fact_reader
        self._gaps = NetworkGapQueryService(fact_reader, profile_reader)

    def get_for_current_user(self, current_person_id: UUID) -> tuple[Insight, ...]:
        return build_insights(
            self._gaps.get_gaps(current_person_id),
            self._fact_reader.list_person_skills_for(current_person_id),
        )
