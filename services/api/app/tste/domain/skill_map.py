"""Skill dictionary for the Capability Graph (ADR-015, DR-13). Pure and versioned.

Only same-meaning names (``alias_of``) are normalised. Related-but-different skills are never
merged and never satisfy a requirement. The shipped dictionary is empty on purpose: which names
mean the same thing is an open question for the owners of the skill master (OQ-04).
"""

from typing import Self

from pydantic import model_validator

from app.tste.domain.base import TsteModel
from app.tste.domain.models import SkillId

SKILL_MAP_VERSION = "skill-map-v1"


class SkillDictionary(TsteModel):
    version: str
    aliases: dict[SkillId, SkillId] = {}

    @model_validator(mode="after")
    def _plain_aliases(self) -> Self:
        for alias, canonical in self.aliases.items():
            if alias == canonical:
                raise ValueError(f"{alias}: an alias cannot name itself")
            if canonical in self.aliases:
                raise ValueError(f"{alias}: the canonical name {canonical} is itself an alias")
        return self

    def canonical(self, skill_id: str) -> str:
        return self.aliases.get(skill_id, skill_id)

    def is_alias(self, skill_id: str) -> bool:
        return skill_id in self.aliases


SKILL_MAP_V1 = SkillDictionary(version=SKILL_MAP_VERSION)
