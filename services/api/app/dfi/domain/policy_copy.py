"""A read-only copy of the rules and the delegation ledger, with where it came from (ADR-021 S-3b).

The source of truth is an organisational record this tool does not own (OQ-DFI-01/02). What is
held here is a copy, with the name and version of that record, the date it was last updated, and
the date it was copied. Nothing in the tool edits a copy. Until Delivery, Legal and Security say
which record is the source, only synthetic copies are accepted.
"""

from datetime import date
from typing import Literal, Self

from pydantic import model_validator

from app.dfi.domain.base import DfiModel, Identifier, Text
from app.dfi.domain.delegation import Delegation
from app.dfi.domain.policy import PolicySet


class CopySource(DfiModel):
    """Where a copy came from. Shown as is; never read as a ruling."""

    source_label: Text
    source_version: Identifier
    source_updated_on: date
    copied_on: date
    # Only "synthetic" is accepted. Widening this needs the approval to use real data (G3).
    data_class: Literal["synthetic"]

    @model_validator(mode="after")
    def _copied_after_updated(self) -> Self:
        if self.copied_on < self.source_updated_on:
            raise ValueError("a copy cannot be made before the source was updated")
        return self


class PolicyCopy(DfiModel):
    source: CopySource
    policy: PolicySet
    delegations: tuple[Delegation, ...] = ()

    @model_validator(mode="after")
    def _unique_delegations(self) -> Self:
        ids = [d.delegation_id for d in self.delegations]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate delegation_id")
        return self
