from typing import Self

from pydantic import Field, model_validator

from app.tste.domain.base import TsteModel
from app.tste.domain.models import Identifier


class Assignment(TsteModel):
    role_id: Identifier
    person_id: Identifier
    hours_per_week: float | None = Field(default=None, gt=0, le=60)
    is_stretch: bool = False


class RuleConfirmation(TsteModel):
    """A human confirmed/approved a role's hard rule for a specific person."""

    role_id: Identifier
    rule_index: int = Field(ge=0)
    person_id: Identifier


class Backup(TsteModel):
    """A stand-in who could take over a role. Not counted in normal-time load; needs agreement."""

    role_id: Identifier
    person_id: Identifier


class TeamProposal(TsteModel):
    """A candidate team. Used for generated scenarios and for manually edited ones alike."""

    assignments: tuple[Assignment, ...] = ()
    confirmations: tuple[RuleConfirmation, ...] = ()
    backups: tuple[Backup, ...] = ()

    @model_validator(mode="after")
    def _one_assignee_per_role(self) -> Self:
        role_ids = [a.role_id for a in self.assignments]
        if len(role_ids) != len(set(role_ids)):
            raise ValueError("a role can have only one assignee in a proposal")
        return self

    def assignee_of(self, role_id: str) -> Assignment | None:
        return next((a for a in self.assignments if a.role_id == role_id), None)
