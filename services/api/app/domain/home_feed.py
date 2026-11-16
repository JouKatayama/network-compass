from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID


class NetworkUpdateType(StrEnum):
    INTERACTION_RECORDED = "INTERACTION_RECORDED"
    RELATIONSHIP_RECONNECTED = "RELATIONSHIP_RECONNECTED"
    RELATIONSHIP_DORMANT = "RELATIONSHIP_DORMANT"


@dataclass(frozen=True, slots=True)
class NetworkUpdateItem:
    type: NetworkUpdateType
    person_id: UUID
    occurred_at: datetime
    label: str


@dataclass(frozen=True, slots=True)
class NetworkInsight:
    text: str
    active_count: int
    dormant_count: int
