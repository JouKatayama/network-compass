"""TCI's own synthetic work data. Nothing here is read from TSTE or from Network."""

from datetime import date

from app.tci.domain.base import Identifier, TciModel, Text
from app.tci.domain.enums import AssetKind, Purpose, ReuseRights


class Source(TciModel):
    """Where a statement comes from. A source that is revoked or expired supports nothing."""

    source_ref: Identifier
    project_id: Identifier
    title: Text
    version: Identifier
    updated_at: date
    valid_until: date | None = None
    revoked: bool = False

    def is_usable(self, as_of: date) -> bool:
        return not self.revoked and (self.valid_until is None or self.valid_until >= as_of)


class Decision(TciModel):
    decision_id: Identifier
    text: Text
    source_ref: Identifier


class Role(TciModel):
    role_id: Identifier
    project_id: Identifier
    title: Text
    responsibility: Text
    source_ref: Identifier


class Task(TciModel):
    task_id: Identifier
    project_id: Identifier
    title: Text
    role_id: Identifier
    review_role_id: Identifier | None = None
    skill_ids: tuple[Identifier, ...] = ()
    source_ref: Identifier


class Project(TciModel):
    project_id: Identifier
    name: Text
    goal: Text
    goal_source_ref: Identifier
    context: Text
    context_source_ref: Identifier
    review_method: Text
    review_source_ref: Identifier
    decisions: tuple[Decision, ...] = ()
    must_read_refs: tuple[Identifier, ...] = ()


class Membership(TciModel):
    project_id: Identifier
    joined_on: date
    role_ids: tuple[Identifier, ...] = ()
    task_ids: tuple[Identifier, ...] = ()


class Member(TciModel):
    member_id: Identifier
    memberships: tuple[Membership, ...] = ()


class Asset(TciModel):
    """A reusable asset as the catalogue describes it. The owner is not part of the model."""

    asset_id: Identifier
    project_id: Identifier
    name: Text
    kind: AssetKind
    task_ids: tuple[Identifier, ...] = ()
    skill_ids: tuple[Identifier, ...] = ()
    reuse_rights: ReuseRights
    purposes: tuple[Purpose, ...] = ()
    valid_until: date | None = None
    source_ref: Identifier

    def is_usable(self, as_of: date) -> bool:
        return (
            self.reuse_rights is ReuseRights.PERMITTED
            and Purpose.TEAM_CONTEXT in self.purposes
            and (self.valid_until is None or self.valid_until >= as_of)
        )


class TciDataset(TciModel):
    policy_version: Identifier
    as_of: date
    projects: tuple[Project, ...]
    roles: tuple[Role, ...]
    tasks: tuple[Task, ...]
    members: tuple[Member, ...]
    sources: tuple[Source, ...]
    assets: tuple[Asset, ...]
