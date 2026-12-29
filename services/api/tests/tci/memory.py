"""In-memory stores for the TCI service tests. Keyed by member, like the real ones."""

from collections.abc import Sequence
from datetime import datetime

from app.tci.domain.enums import ItemKind
from app.tci.domain.onboarding import OwnItem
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


class MemoryOnboarding:
    """A member's ticks and own items, keyed by member and project first, like the real store."""

    def __init__(self) -> None:
        self.own: dict[tuple[str, str], dict[str, OwnItem]] = {}
        self.ticks: dict[tuple[str, str], set[str]] = {}

    def own_items(self, actor_id: str, project_id: str) -> tuple[OwnItem, ...]:
        return tuple(self.own.get((actor_id, project_id), {}).values())

    def checked(self, actor_id: str, project_id: str) -> frozenset[str]:
        return frozenset(self.ticks.get((actor_id, project_id), set()))

    def put_own(self, actor_id: str, project_id: str, item: OwnItem, at: datetime) -> None:
        self.own.setdefault((actor_id, project_id), {})[item.item_id] = item

    def remove_own(self, actor_id: str, project_id: str, item_id: str) -> None:
        self.own.get((actor_id, project_id), {}).pop(item_id, None)
        self.ticks.get((actor_id, project_id), set()).discard(item_id)

    def set_checked(
        self, actor_id: str, project_id: str, item_id: str, checked: bool, at: datetime
    ) -> None:
        ticks = self.ticks.setdefault((actor_id, project_id), set())
        if checked:
            ticks.add(item_id)
        else:
            ticks.discard(item_id)

    def clear(self, actor_id: str, project_id: str) -> None:
        self.own.pop((actor_id, project_id), None)
        self.ticks.pop((actor_id, project_id), None)

    def forget_checks(self, actor_id: str, project_id: str, item_ids: frozenset[str]) -> None:
        self.ticks.get((actor_id, project_id), set()).difference_update(item_ids)
