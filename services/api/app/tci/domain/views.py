"""What a member is shown. Every item carries where it came from; nothing is scored or ranked."""

from datetime import date

from app.tci.domain.base import Identifier, TciModel, Text
from app.tci.domain.enums import AssetKind, BlockKind, ItemKind, ReasonCode

SYNTHETIC_DISCLAIMER = "これは架空データです。実在の人物・案件・資料の評価ではありません。"
SHADOW_DISCLAIMER = "Shadow Mode: 画面に出すだけで、配置・評価・承認には使いません。"
ACCESS_SCOPE = "same_project_member"
UNKNOWN_TEXT = "情報未確認"


class ProjectLabel(TciModel):
    project_id: Identifier
    name: Text


class ProjectList(TciModel):
    projects: tuple[ProjectLabel, ...]
    data_class: str = "synthetic"
    mode: str = "shadow"
    disclaimer: str = f"{SYNTHETIC_DISCLAIMER}{SHADOW_DISCLAIMER}"


class EvidenceRef(TciModel):
    source_ref: Identifier
    title: Text
    version: Identifier
    updated_at: date


class BriefItem(TciModel):
    text: Text
    evidence: EvidenceRef
    access_scope: str = ACCESS_SCOPE


class BriefBlock(TciModel):
    kind: BlockKind
    title: Text
    items: tuple[BriefItem, ...]
    unknown: bool
    note: str | None = None


class BriefView(TciModel):
    project_id: Identifier
    project_name: Text
    blocks: tuple[BriefBlock, ...]
    unknown_fields: tuple[BlockKind, ...]
    policy_version: Identifier
    as_of: date
    access_scope: str = ACCESS_SCOPE
    data_class: str = "synthetic"
    mode: str = "shadow"
    disclaimer: str = f"{SYNTHETIC_DISCLAIMER}{SHADOW_DISCLAIMER}"


class Recommendation(TciModel):
    recommendation_id: Identifier
    item_kind: ItemKind
    project_id: Identifier
    target_ref: Identifier
    title: Text
    item_label: Text
    reuse_status: str | None
    reason_codes: tuple[ReasonCode, ...]
    reason_text: Text
    task_id: Identifier | None
    task_title: Text | None
    evidence: tuple[EvidenceRef, ...]
    permission_scope: str = ACCESS_SCOPE
    expires_at: date | None


class RecommendationList(TciModel):
    project_id: Identifier
    items: tuple[Recommendation, ...]
    has_more: bool
    policy_version: Identifier
    as_of: date
    # What this member marked as wrong and so set aside. Only theirs; it can be brought back.
    hidden: tuple[Recommendation, ...] = ()
    data_class: str = "synthetic"
    mode: str = "shadow"
    disclaimer: str = f"{SYNTHETIC_DISCLAIMER}{SHADOW_DISCLAIMER}"


class Explanation(TciModel):
    recommendation: Recommendation
    why: tuple[Text, ...]
    unknown_fields: tuple[Text, ...]
    policy_version: Identifier
    as_of: date
    data_class: str = "synthetic"
    mode: str = "shadow"
    disclaimer: str = f"{SYNTHETIC_DISCLAIMER}{SHADOW_DISCLAIMER}"


class LibraryAsset(TciModel):
    """One asset a member may reuse in one of their own projects (UI-26). Metadata only."""

    asset_id: Identifier
    project_id: Identifier
    project_name: Text
    name: Text
    kind: AssetKind
    item_label: Text
    reuse_status: str  # always "permitted": nothing else is listed
    evidence: EvidenceRef
    expires_at: date | None
    permission_scope: str = ACCESS_SCOPE


class AssetLibrary(TciModel):
    """Only what this member may reuse. What they may not is neither listed nor counted."""

    items: tuple[LibraryAsset, ...]
    policy_version: Identifier
    as_of: date
    data_class: str = "synthetic"
    mode: str = "shadow"
    disclaimer: str = f"{SYNTHETIC_DISCLAIMER}{SHADOW_DISCLAIMER}"
