"""One line of a member's Learning Journal, and what the member can take out of it.

Free text the member writes for themself. Nothing in it is read, scored, summarised, tagged or
compared by this tool, and there is no field for sharing: it is not for a lead, a mentor or a
team. Missing entries mean nothing about a person.
"""

from datetime import UTC, date, datetime
from typing import Annotated, Literal

from pydantic import AwareDatetime, StringConstraints

from app.journal.domain.base import Identifier, JournalModel

MAX_ENTRIES = 500  # per member
LEARNED = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
NEXT_STEP = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
RETENTION_DAYS = 365  # provisional (ADR-021 S-4); the operator command deletes by age alone
DISCLAIMER = (
    "試行の環境です。実在の人・案件のデータは入れないでください。"
    "Shadow Mode: 本人の記録として残すだけで、評価・配置・承認には使いません。"
)


class EntryBody(JournalModel):
    """What the member writes. The id and the times are the server's."""

    entry_on: date  # the day it is about, chosen by the member
    learned: LEARNED
    next_step: NEXT_STEP | None = None


class JournalEntry(JournalModel):
    entry_id: Identifier
    entry_on: date
    learned: LEARNED
    next_step: NEXT_STEP | None = None
    created_at: AwareDatetime
    updated_at: AwareDatetime


class JournalList(JournalModel):
    entries: tuple[JournalEntry, ...]
    max_entries: int = MAX_ENTRIES
    retention_days: int = RETENTION_DAYS
    note: str = (
        "自分だけが読める記録です。上司・メンター・チーム・管理者には見えず、"
        "評価・配置・集計にも使いません。いつでも書き出し・削除ができます。"
    )
    data_class: str = "synthetic"
    mode: str = "shadow"
    disclaimer: str = DISCLAIMER


class JournalExport(JournalModel):
    format: Literal["journal-export-v1"] = "journal-export-v1"
    exported_at: AwareDatetime
    entries: tuple[JournalEntry, ...]
    data_class: str = "synthetic"
    mode: str = "shadow"
    disclaimer: str = DISCLAIMER


def now_utc() -> datetime:
    return datetime.now(UTC)
