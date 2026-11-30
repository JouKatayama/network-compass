"""In-memory stores for the TCI service tests. Keyed by member, like the real ones."""

from collections.abc import Sequence
from datetime import datetime

from app.tci.domain.enums import ItemKind
from app.tci.domain.preferences import FeedbackLabel, normalised


class MemoryFeedback:
    def __init__(self) -> None:
        self.rows: dict[tuple[str, str], tuple[FeedbackLabel, datetime]] = {}

    def put(
        self, actor_id: str, recommendation_id: str, label: FeedbackLabel, at: datetime
    ) -> None:
        self.rows[(actor_id, recommendation_id)] = (label, at)

    def remove(self, actor_id: str, recommendation_id: str) -> None:
        self.rows.pop((actor_id, recommendation_id), None)

    def remove_all(self, actor_id: str) -> None:
        for key in [k for k in self.rows if k[0] == actor_id]:
            del self.rows[key]

    def given_by(
        self, actor_id: str, recommendation_ids: Sequence[str]
    ) -> dict[str, FeedbackLabel]:
        return {
            rid: self.rows[(actor_id, rid)][0]
            for rid in recommendation_ids
            if (actor_id, rid) in self.rows
        }


class MemoryPreferences:
    def __init__(self) -> None:
        self.rows: dict[str, tuple[ItemKind, ...]] = {}

    def shown_kinds(self, actor_id: str) -> tuple[ItemKind, ...] | None:
        return self.rows.get(actor_id)

    def put_shown_kinds(self, actor_id: str, kinds: tuple[ItemKind, ...], at: datetime) -> None:
        self.rows[actor_id] = normalised(kinds)
