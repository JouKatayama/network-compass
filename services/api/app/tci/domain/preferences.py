"""What a member says about what they were shown, and what they choose to be shown. Pure.

Feedback is about the work information (was this document useful, needless or wrong), never about
a person. It is stored for the member who gave it and for nobody else: no total per person, no
list across members, no way for another role to read it. Settings only change what the member's own
list shows; nothing here sends anything anywhere.
"""

from enum import StrEnum

from pydantic import field_validator

from app.tci.domain.base import Identifier, TciModel
from app.tci.domain.enums import ItemKind
from app.tci.domain.views import SHADOW_DISCLAIMER, SYNTHETIC_DISCLAIMER

# Provisional, until Privacy decides: a reaction is dropped when it has not been touched this long.
RETENTION_DAYS = 90


class FeedbackLabel(StrEnum):
    USEFUL = "useful"
    NOT_NEEDED = "not_needed"
    WRONG_INFO = "wrong_info"


class FeedbackBody(TciModel):
    label: FeedbackLabel


class FeedbackEntry(TciModel):
    recommendation_id: Identifier
    label: FeedbackLabel


class FeedbackList(TciModel):
    project_id: Identifier
    entries: tuple[FeedbackEntry, ...]
    data_class: str = "synthetic"
    mode: str = "shadow"
    disclaimer: str = f"{SYNTHETIC_DISCLAIMER}{SHADOW_DISCLAIMER}"


KIND_ORDER = {kind: i for i, kind in enumerate(ItemKind)}
DEFAULT_SHOWN_KINDS: tuple[ItemKind, ...] = tuple(ItemKind)


def normalised(kinds: tuple[ItemKind, ...]) -> tuple[ItemKind, ...]:
    """Each kind once, in a fixed order, so the same choice is always stored the same way."""
    return tuple(sorted(set(kinds), key=KIND_ORDER.__getitem__))


class Settings(TciModel):
    """Which kinds of recommendation the member's own list shows. Both, by default."""

    shown_kinds: tuple[ItemKind, ...] = DEFAULT_SHOWN_KINDS

    @field_validator("shown_kinds")
    @classmethod
    def _once_each(cls, kinds: tuple[ItemKind, ...]) -> tuple[ItemKind, ...]:
        return normalised(kinds)
