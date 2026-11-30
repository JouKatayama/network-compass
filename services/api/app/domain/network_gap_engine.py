from __future__ import annotations

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from app.domain.entities import OrganizationUnit, Person
from app.domain.relationships import RelationshipProfile

_LOCATION_DIVERSITY_THRESHOLD = 0.30
_MAX_GAPS = 3
_MAX_ORG_GAPS = 2


@dataclass(frozen=True, slots=True)
class NetworkGapItem:
    gap_type: Literal["ORG_DIVERSITY", "LOCATION_DIVERSITY"]
    label: str
    severity: Literal["LOW", "MEDIUM", "HIGH"]
    organization_id: UUID | None = None
    organization_name: str | None = None


@dataclass(frozen=True, slots=True)
class NetworkGapReport:
    gaps: tuple[NetworkGapItem, ...]


class NetworkGapEngine:
    def analyze(
        self,
        current_person_id: UUID,
        people: tuple[Person, ...],
        org_units: tuple[OrganizationUnit, ...],
        profiles: tuple[RelationshipProfile, ...],
    ) -> NetworkGapReport:
        people_by_id = {p.id: p for p in people}
        current = people_by_id.get(current_person_id)

        hop1_ids: set[UUID] = set()
        for profile in profiles:
            pair = profile.pair
            if pair.person_a_id == current_person_id:
                hop1_ids.add(pair.person_b_id)
            elif pair.person_b_id == current_person_id:
                hop1_ids.add(pair.person_a_id)

        gaps: list[NetworkGapItem] = []

        # Axis 1: ORG_DIVERSITY
        connected_org_ids: set[UUID] = set()
        for pid in hop1_ids:
            person = people_by_id.get(pid)
            if person and person.primary_organization_unit_id is not None:
                connected_org_ids.add(person.primary_organization_unit_id)

        current_org_id = current.primary_organization_unit_id if current else None
        missing_orgs = [
            unit
            for unit in org_units
            if unit.id not in connected_org_ids and unit.id != current_org_id
        ]

        if missing_orgs:
            if len(missing_orgs) >= 3:
                org_severity: Literal["LOW", "MEDIUM", "HIGH"] = "HIGH"
            else:
                org_severity = "MEDIUM"
            for unit in missing_orgs[:_MAX_ORG_GAPS]:
                gaps.append(
                    NetworkGapItem(
                        gap_type="ORG_DIVERSITY",
                        label=f"{unit.name}とのつながりがない",
                        severity=org_severity,
                        organization_id=unit.id,
                        organization_name=unit.name,
                    )
                )

        # Axis 2: LOCATION_DIVERSITY
        if current and hop1_ids:
            current_location = current.location
            different_count = sum(
                1
                for pid in hop1_ids
                if (p := people_by_id.get(pid)) is not None and p.location != current_location
            )
            ratio = different_count / len(hop1_ids)
            if ratio < _LOCATION_DIVERSITY_THRESHOLD:
                gaps.append(
                    NetworkGapItem(
                        gap_type="LOCATION_DIVERSITY",
                        label="海外・他拠点との接点が少ない",
                        severity="MEDIUM",
                    )
                )

        return NetworkGapReport(gaps=tuple(gaps[:_MAX_GAPS]))
