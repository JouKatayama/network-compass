"""A member's own Growth Studio profile, and what the member can take out of it.

What the member wants to work on, what they have done, which kind of support they prefer right
now, and the learning opportunities they picked for themself. Nothing in it is read, scored,
summarised, matched or compared by this tool, and there is no field for sharing: it is not for a
lead, a mentor or a team. The support mode is a choice the member can change at any time, not a
class a person belongs to. Having nothing here means nothing about a person.
"""

from typing import Annotated, Literal

from pydantic import AwareDatetime, StringConstraints, field_validator

from app.growth.domain.base import GrowthModel

RETENTION_DAYS = 365  # provisional (ADR-021 S-4); the operator command deletes by age alone
DISCLAIMER = (
    "試行の環境です。実在の人・案件のデータは入れないでください。"
    "Shadow Mode: 本人の記録として残すだけで、評価・配置・承認には使いません。"
)
MAX_FOCUS = 5
MAX_EXPERIENCES = 10
MAX_OPPORTUNITIES = 10

Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
SupportMode = Literal["challenge", "structured_support"]


def _distinct(values: tuple[str, ...]) -> tuple[str, ...]:
    if len(set(values)) != len(values):
        raise ValueError("the same line twice")
    return values


class ProfileBody(GrowthModel):
    """What the member writes. The times are the server's."""

    support_mode: SupportMode | None = None  # not chosen = nothing chosen, not a weak signal
    focus: tuple[Line, ...] = ()
    experiences: tuple[Line, ...] = ()
    chosen_opportunities: tuple[Line, ...] = ()

    @field_validator("focus")
    @classmethod
    def _focus(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(value) > MAX_FOCUS:
            raise ValueError(f"at most {MAX_FOCUS}")
        return _distinct(value)

    @field_validator("experiences")
    @classmethod
    def _experiences(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(value) > MAX_EXPERIENCES:
            raise ValueError(f"at most {MAX_EXPERIENCES}")
        return _distinct(value)

    @field_validator("chosen_opportunities")
    @classmethod
    def _opportunities(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(value) > MAX_OPPORTUNITIES:
            raise ValueError(f"at most {MAX_OPPORTUNITIES}")
        return _distinct(value)


class GrowthProfile(ProfileBody):
    created_at: AwareDatetime
    updated_at: AwareDatetime


class GrowthView(GrowthModel):
    profile: GrowthProfile | None  # None: the member has not written one yet
    retention_days: int = RETENTION_DAYS
    note: str = (
        "自分だけが読める記録です。上司・メンター・チーム・管理者には見えず、"
        "評価・配置・集計にも使いません。支援のモードはいつでも変えられ、"
        "書かなくても何も不利になりません。いつでも書き出し・削除ができます。"
    )
    data_class: str = "synthetic"
    mode: str = "shadow"
    disclaimer: str = DISCLAIMER


class GrowthExport(GrowthModel):
    format: Literal["growth-export-v1"] = "growth-export-v1"
    exported_at: AwareDatetime
    profile: GrowthProfile | None
    data_class: str = "synthetic"
    mode: str = "shadow"
    disclaimer: str = DISCLAIMER
