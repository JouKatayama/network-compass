"""What the member-facing service needs to remember. Both are keyed by the member who owns them."""

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol

from app.tci.domain.enums import ItemKind
from app.tci.domain.preferences import FeedbackLabel


class FeedbackStore(Protocol):
    def put(
        self, actor_id: str, recommendation_id: str, label: FeedbackLabel, at: datetime
    ) -> None: ...

    def remove(self, actor_id: str, recommendation_id: str) -> None: ...

    def remove_all(self, actor_id: str) -> None: ...

    def given_by(
        self, actor_id: str, recommendation_ids: Sequence[str]
    ) -> dict[str, FeedbackLabel]: ...


class PreferenceStore(Protocol):
    def shown_kinds(self, actor_id: str) -> tuple[ItemKind, ...] | None: ...

    def put_shown_kinds(self, actor_id: str, kinds: tuple[ItemKind, ...], at: datetime) -> None: ...
