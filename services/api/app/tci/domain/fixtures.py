"""TCI's own synthetic work data (DR-23). Fictional people, projects and documents only.

It shares identifiers with the TSTE demo only where a test checks that they line up; nothing is
read from TSTE at run time.
"""

from datetime import date

from app.tci.domain.enums import AssetKind, Purpose, ReuseRights
from app.tci.domain.models import (
    Asset,
    Decision,
    Member,
    Membership,
    Project,
    Role,
    Source,
    Task,
    TciDataset,
)

AS_OF = date(2026, 11, 17)
POLICY_VERSION = "tci-policy-1"
ONBOARDING_DAYS = 30

_A = "project-demo-a"
_B = "project-demo-b"
_NOV = date(2026, 11, 10)
_OCT = date(2026, 10, 20)


def _source(
    ref: str,
    project: str,
    title: str,
    version: str,
    updated: date,
    *,
    valid_until: date | None = None,
    revoked: bool = False,
) -> Source:
    return Source(
        source_ref=ref,
        project_id=project,
        title=title,
        version=version,
        updated_at=updated,
        valid_until=valid_until,
        revoked=revoked,
    )


SOURCES = (
    _source("src-a-goal", _A, "プロジェクト概要（架空）", "2", _NOV),
    _source("src-a-context", _A, "背景メモ（架空）", "1", _OCT),
    _source("src-a-review", _A, "レビュー運用メモ（架空）", "1", _OCT),
    _source("src-a-role-1", _A, "Role Card: AI 設計担当（架空）", "1", _OCT),
    _source("src-a-role-2", _A, "Role Card: レビュー担当（架空）", "1", _OCT),
    _source("src-a-role-3", _A, "Role Card: 顧客調整担当（架空）", "1", _OCT),
    _source("src-a-task-1", _A, "作業一覧: 設計案の作成（架空）", "1", _OCT),
    _source("src-a-task-2", _A, "作業一覧: 設計案のレビュー（架空）", "1", _OCT),
    _source("src-a-task-3", _A, "作業一覧: 設計メモの更新（架空）", "1", _OCT),
    _source("src-a-task-4", _A, "作業一覧: 顧客要望の整理（架空）", "1", _OCT),
    _source("src-a-dec-1", _A, "決定記録: レビューの曜日（架空）", "1", _NOV),
    _source("src-a-dec-2", _A, "決定記録: 旧方式の扱い（架空）", "1", _OCT, revoked=True),
    _source("src-a-must-1", _A, "設計方針メモ（架空）", "3", date(2026, 11, 12)),
    _source(
        "src-a-must-2",
        _A,
        "旧手順書（架空）",
        "1",
        date(2026, 6, 1),
        valid_until=date(2026, 10, 31),
    ),
    _source("src-asset-template", _A, "資産台帳: 設計レビュー用テンプレート", "1", _OCT),
    _source("src-asset-checklist", _A, "資産台帳: レビュー観点チェックリスト", "1", _OCT),
    _source("src-asset-faq", _A, "資産台帳: 顧客問い合わせ対応メモ", "1", _OCT),
    _source("src-asset-restricted", _A, "資産台帳: 顧客X向け提案書", "1", _OCT),
    _source("src-asset-approval", _A, "資産台帳: 設計ドラフト Agent", "1", _OCT),
    _source("src-asset-expired", _A, "資産台帳: 旧設計ガイド", "1", _OCT),
    _source("src-asset-nopurpose", _A, "資産台帳: 用途未設定の資料", "1", _OCT),
    _source("src-asset-unknown", _A, "資産台帳: 権利未確認の資料", "1", _OCT),
    _source("src-asset-revoked", _A, "資産台帳: 出典が取り消された資料", "1", _OCT, revoked=True),
    _source("src-b-goal", _B, "プロジェクト概要（架空・別案件）", "1", _OCT),
    _source("src-b-context", _B, "背景メモ（架空・別案件）", "1", _OCT),
    _source("src-b-review", _B, "レビュー運用メモ（架空・別案件）", "1", _OCT),
    _source("src-b-role-1", _B, "Role Card（架空・別案件）", "1", _OCT),
    _source("src-b-task-1", _B, "作業一覧（架空・別案件）", "1", _OCT),
    _source("src-asset-b", _B, "資産台帳（架空・別案件）", "1", _OCT),
)

PROJECTS = (
    Project(
        project_id=_A,
        name="AI 設計プロジェクト（架空）",
        goal="顧客向けの AI 設計支援ツールを、年度末までに試験導入する。",
        goal_source_ref="src-a-goal",
        context="現在の設計の進め方は人ごとに違う。まず、設計レビューの型をそろえる。",
        context_source_ref="src-a-context",
        review_method="設計成果物は、レビュー担当の Role が、週 1 回確認して結果を返す。",
        review_source_ref="src-a-review",
        decisions=(
            Decision(
                decision_id="dec-a-1",
                text="設計レビューは、毎週水曜に行う。",
                source_ref="src-a-dec-1",
            ),
            Decision(
                decision_id="dec-a-2",
                text="旧方式の採用は見送る。",
                source_ref="src-a-dec-2",
            ),
        ),
        must_read_refs=("src-a-must-1", "src-a-must-2"),
    ),
    Project(
        project_id=_B,
        name="別案件（架空）",
        goal="別案件の目的。",
        goal_source_ref="src-b-goal",
        context="別案件の背景。",
        context_source_ref="src-b-context",
        review_method="別案件のレビュー方法。",
        review_source_ref="src-b-review",
    ),
)

ROLES = (
    Role(
        role_id="role-a-design",
        project_id=_A,
        title="AI 設計担当",
        responsibility="設計案を作り、レビューに出す。",
        source_ref="src-a-role-1",
    ),
    Role(
        role_id="role-a-review",
        project_id=_A,
        title="レビュー担当",
        responsibility="設計案を確認し、結果を返す。",
        source_ref="src-a-role-2",
    ),
    Role(
        role_id="role-a-customer",
        project_id=_A,
        title="顧客調整担当",
        responsibility="顧客の要望を整理し、設計担当に渡す。",
        source_ref="src-a-role-3",
    ),
    Role(
        role_id="role-b-1",
        project_id=_B,
        title="別案件の担当",
        responsibility="別案件の作業。",
        source_ref="src-b-role-1",
    ),
)

TASKS = (
    Task(
        task_id="task-a-1",
        project_id=_A,
        title="設計案の作成",
        role_id="role-a-design",
        review_role_id="role-a-review",
        skill_ids=("TEC-AIDESIGN",),
        source_ref="src-a-task-1",
    ),
    Task(
        task_id="task-a-2",
        project_id=_A,
        title="設計案のレビュー",
        role_id="role-a-review",
        skill_ids=("TEC-REVIEW",),
        source_ref="src-a-task-2",
    ),
    Task(
        task_id="task-a-3",
        project_id=_A,
        title="設計メモの更新",
        role_id="role-a-design",
        review_role_id="role-a-review",
        skill_ids=("TEC-AIDESIGN",),
        source_ref="src-a-task-3",
    ),
    Task(
        task_id="task-a-4",
        project_id=_A,
        title="顧客要望の整理",
        role_id="role-a-customer",
        skill_ids=("ROL-CUSTCOORD",),
        source_ref="src-a-task-4",
    ),
    Task(
        task_id="task-b-1",
        project_id=_B,
        title="別案件の作業",
        role_id="role-b-1",
        skill_ids=("TEC-AIDESIGN",),
        source_ref="src-b-task-1",
    ),
)

MEMBERS = (
    Member(
        member_id="member-demo-01",
        memberships=(
            Membership(
                project_id=_A,
                joined_on=date(2026, 6, 1),
                role_ids=("role-a-design",),
                task_ids=("task-a-1", "task-a-3"),
            ),
        ),
    ),
    Member(
        member_id="member-demo-02",
        memberships=(
            Membership(
                project_id=_A,
                joined_on=date(2026, 8, 1),
                role_ids=("role-a-review",),
                task_ids=("task-a-2",),
            ),
        ),
    ),
    Member(
        member_id="member-demo-03",
        memberships=(
            Membership(
                project_id=_A,
                joined_on=date(2026, 11, 10),
                role_ids=("role-a-customer",),
                task_ids=("task-a-4",),
            ),
        ),
    ),
    Member(
        member_id="member-demo-04",
        memberships=(
            Membership(
                project_id=_B,
                joined_on=date(2026, 9, 1),
                role_ids=("role-b-1",),
                task_ids=("task-b-1",),
            ),
        ),
    ),
)


def _asset(
    asset_id: str,
    name: str,
    kind: AssetKind,
    source_ref: str,
    *,
    project: str = _A,
    tasks: tuple[str, ...] = (),
    skills: tuple[str, ...] = (),
    rights: ReuseRights = ReuseRights.PERMITTED,
    purposes: tuple[Purpose, ...] = (Purpose.TEAM_CONTEXT,),
    valid_until: date | None = None,
) -> Asset:
    return Asset(
        asset_id=asset_id,
        project_id=project,
        name=name,
        kind=kind,
        task_ids=tasks,
        skill_ids=skills,
        reuse_rights=rights,
        purposes=purposes,
        valid_until=valid_until,
        source_ref=source_ref,
    )


ASSETS = (
    _asset(
        "asset-design-template",
        "設計レビュー用テンプレート（架空）",
        AssetKind.TEMPLATE,
        "src-asset-template",
        tasks=("task-a-1",),
        skills=("TEC-AIDESIGN",),
        valid_until=date(2027, 3, 31),
    ),
    _asset(
        "asset-review-checklist",
        "レビュー観点チェックリスト（架空）",
        AssetKind.DOCUMENT,
        "src-asset-checklist",
        tasks=("task-a-2",),
        skills=("TEC-REVIEW",),
    ),
    _asset(
        "asset-customer-faq",
        "顧客問い合わせ対応メモ（架空）",
        AssetKind.DOCUMENT,
        "src-asset-faq",
        skills=("ROL-CUSTCOORD",),
    ),
    _asset(
        "asset-restricted-deck",
        "顧客X向け提案書（架空）",
        AssetKind.TEMPLATE,
        "src-asset-restricted",
        tasks=("task-a-1",),
        skills=("TEC-AIDESIGN",),
        rights=ReuseRights.NOT_PERMITTED,
    ),
    _asset(
        "asset-draft-agent",
        "設計ドラフト Agent（架空）",
        AssetKind.AGENT,
        "src-asset-approval",
        tasks=("task-a-1",),
        skills=("TEC-AIDESIGN",),
        rights=ReuseRights.REQUIRES_APPROVAL,
    ),
    _asset(
        "asset-old-guide",
        "旧設計ガイド（架空）",
        AssetKind.DOCUMENT,
        "src-asset-expired",
        tasks=("task-a-1",),
        valid_until=date(2026, 10, 31),
    ),
    _asset(
        "asset-no-purpose",
        "用途未設定の資料（架空）",
        AssetKind.DOCUMENT,
        "src-asset-nopurpose",
        tasks=("task-a-1",),
        purposes=(),
    ),
    _asset(
        "asset-unknown-rights",
        "権利未確認の資料（架空）",
        AssetKind.DOCUMENT,
        "src-asset-unknown",
        tasks=("task-a-1",),
        rights=ReuseRights.UNKNOWN,
    ),
    _asset(
        "asset-revoked-source",
        "出典が取り消された資料（架空）",
        AssetKind.DOCUMENT,
        "src-asset-revoked",
        tasks=("task-a-1",),
    ),
    _asset(
        "asset-b-memo",
        "別案件の設計メモ（架空）",
        AssetKind.DOCUMENT,
        "src-asset-b",
        project=_B,
        tasks=("task-b-1",),
        skills=("TEC-AIDESIGN",),
    ),
)

SYNTHETIC_TCI_V1 = TciDataset(
    policy_version=POLICY_VERSION,
    as_of=AS_OF,
    projects=PROJECTS,
    roles=ROLES,
    tasks=TASKS,
    members=MEMBERS,
    sources=SOURCES,
    assets=ASSETS,
)
