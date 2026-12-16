"""Catch-up, recommendations and explanations from TCI's own synthetic data. Pure.

Order of work, as the proposal asks: who may see this project, then which sources and assets may
be used, then the wording and its source. A statement with no usable source is not shown; a block
with nothing to show says "情報未確認" rather than filling the gap. Nobody is ranked: the order is
fixed by the data (tasks in the order they were assigned, then identifiers).
"""

import hashlib
from dataclasses import dataclass
from datetime import date, timedelta

from app.tci.domain.enums import BlockKind, ItemKind, ReasonCode
from app.tci.domain.fixtures import ONBOARDING_DAYS
from app.tci.domain.models import (
    Asset,
    Member,
    Membership,
    Project,
    Source,
    Task,
    TciDataset,
)
from app.tci.domain.views import (
    UNKNOWN_TEXT,
    AssetLibrary,
    BriefBlock,
    BriefItem,
    BriefView,
    EvidenceRef,
    Explanation,
    LibraryAsset,
    ProjectLabel,
    ProjectList,
    Recommendation,
)

MAX_SHOWN = 5

BLOCK_TITLE: dict[BlockKind, str] = {
    BlockKind.GOAL_AND_CONTEXT: "目的・背景",
    BlockKind.MY_ASSIGNMENTS: "あなたの担当",
    BlockKind.DECISIONS: "決まっていること",
    BlockKind.MUST_READ: "必読資料",
    BlockKind.REVIEW_METHOD: "レビューの方法",
}

REASON_TEXT: dict[ReasonCode, str] = {
    ReasonCode.KNOWLEDGE_REUSE: "担当タスク「{task}」で使える、再利用が承認済みの資料です。",
    ReasonCode.TASK_SKILL_RELEVANCE: "担当タスク「{task}」に必要なスキルに関連します。",
    ReasonCode.PROJECT_ONBOARDING: "案件に新しく参画したため、まず読む資料です。",
}

ASSET_LABEL = {"document": "資料", "template": "テンプレート", "agent": "Agent"}


@dataclass(frozen=True)
class MemberContext:
    """A member who may see one project. Built only after the membership has been checked."""

    member: Member
    membership: Membership
    project: Project


def find_context(dataset: TciDataset, actor_id: str, project_id: str) -> MemberContext | None:
    """None for an unknown project, a project the actor is not in, and an unknown actor alike."""
    member = next((m for m in dataset.members if m.member_id == actor_id), None)
    if member is None:
        return None
    membership = next((m for m in member.memberships if m.project_id == project_id), None)
    project = next((p for p in dataset.projects if p.project_id == project_id), None)
    if membership is None or project is None:
        return None
    return MemberContext(member, membership, project)


def projects_of(dataset: TciDataset, actor_id: str) -> ProjectList:
    member = next((m for m in dataset.members if m.member_id == actor_id), None)
    names = {p.project_id: p.name for p in dataset.projects}
    labels = (
        tuple(
            ProjectLabel(project_id=m.project_id, name=names[m.project_id])
            for m in sorted(member.memberships, key=lambda m: m.project_id)
            if m.project_id in names
        )
        if member
        else ()
    )
    return ProjectList(projects=labels)


def usable_source(dataset: TciDataset, source_ref: str, project_id: str) -> Source | None:
    """A source supports a statement only inside its own project, unrevoked and unexpired."""
    source = next((s for s in dataset.sources if s.source_ref == source_ref), None)
    if source is None or source.project_id != project_id or not source.is_usable(dataset.as_of):
        return None
    return source


def _evidence(source: Source) -> EvidenceRef:
    return EvidenceRef(
        source_ref=source.source_ref,
        title=source.title,
        version=source.version,
        updated_at=source.updated_at,
    )


def _item(dataset: TciDataset, project_id: str, text: str, source_ref: str) -> BriefItem | None:
    source = usable_source(dataset, source_ref, project_id)
    return None if source is None else BriefItem(text=text, evidence=_evidence(source))


def _block(kind: BlockKind, items: list[BriefItem | None], note: str) -> BriefBlock:
    shown = tuple(i for i in items if i is not None)
    return BriefBlock(
        kind=kind,
        title=BLOCK_TITLE[kind],
        items=shown,
        unknown=not shown,
        note=None if shown else f"{UNKNOWN_TEXT}（{note}）",
    )


def _my_tasks(dataset: TciDataset, ctx: MemberContext) -> list[Task]:
    by_id = {t.task_id: t for t in dataset.tasks if t.project_id == ctx.project.project_id}
    return [by_id[i] for i in ctx.membership.task_ids if i in by_id]


def build_brief(dataset: TciDataset, ctx: MemberContext) -> BriefView:
    pid = ctx.project.project_id
    project = ctx.project
    roles = {r.role_id: r for r in dataset.roles if r.project_id == pid}
    mine: list[BriefItem | None] = [
        _item(dataset, pid, f"{roles[i].title}: {roles[i].responsibility}", roles[i].source_ref)
        for i in ctx.membership.role_ids
        if i in roles
    ]
    for task in _my_tasks(dataset, ctx):
        reviewer = roles.get(task.review_role_id) if task.review_role_id else None
        suffix = f"（レビュー担当: {reviewer.title}）" if reviewer else ""
        mine.append(_item(dataset, pid, f"担当タスク: {task.title}{suffix}", task.source_ref))
    must_read = []
    for ref in project.must_read_refs:
        source = usable_source(dataset, ref, pid)
        if source is not None:
            must_read.append(BriefItem(text=source.title, evidence=_evidence(source)))
    blocks = (
        _block(
            BlockKind.GOAL_AND_CONTEXT,
            [
                _item(dataset, pid, project.goal, project.goal_source_ref),
                _item(dataset, pid, project.context, project.context_source_ref),
            ],
            "出典のある目的・背景がありません",
        ),
        _block(BlockKind.MY_ASSIGNMENTS, mine, "担当の出典がありません"),
        _block(
            BlockKind.DECISIONS,
            [_item(dataset, pid, d.text, d.source_ref) for d in project.decisions],
            "出典のある決定がありません",
        ),
        _block(BlockKind.MUST_READ, list(must_read), "有効な必読資料がありません"),
        _block(
            BlockKind.REVIEW_METHOD,
            [_item(dataset, pid, project.review_method, project.review_source_ref)],
            "出典のあるレビュー方法がありません",
        ),
    )
    return BriefView(
        project_id=pid,
        project_name=project.name,
        blocks=blocks,
        unknown_fields=tuple(b.kind for b in blocks if b.unknown),
        policy_version=dataset.policy_version,
        as_of=dataset.as_of,
    )


def recommendation_id(dataset: TciDataset, actor_id: str, project_id: str, target: str) -> str:
    """Stable for the same actor, project, target and policy version. It is not a secret."""
    digest = hashlib.sha256(
        f"{dataset.policy_version}|{actor_id}|{project_id}|{target}".encode()
    ).hexdigest()
    return f"tci-rec-{digest[:16]}"


def _asset_usable_for(dataset: TciDataset, asset: Asset, project_id: str) -> Source | None:
    """The asset's source, only when the asset may be shown to a member of this project."""
    if asset.project_id != project_id or not asset.is_usable(dataset.as_of):
        return None
    return usable_source(dataset, asset.source_ref, project_id)


def _expiry(*dates: date | None) -> date | None:
    known = [d for d in dates if d is not None]
    return min(known) if known else None


def _knowledge(dataset: TciDataset, ctx: MemberContext, tasks: list[Task]) -> list[Recommendation]:
    pid = ctx.project.project_id
    found: list[Recommendation] = []
    for asset in sorted(dataset.assets, key=lambda a: a.asset_id):
        source = _asset_usable_for(dataset, asset, pid)
        if source is None:
            continue
        by_task = next((t for t in tasks if t.task_id in asset.task_ids), None)
        by_skill = next(
            (t for t in tasks if set(t.skill_ids) & set(asset.skill_ids)),
            None,
        )
        if by_task is None and by_skill is None:
            continue
        codes: list[ReasonCode] = []
        if by_task is not None:
            codes.append(ReasonCode.KNOWLEDGE_REUSE)
        if by_skill is not None:
            codes.append(ReasonCode.TASK_SKILL_RELEVANCE)
        task = by_task or by_skill
        assert task is not None
        found.append(
            Recommendation(
                recommendation_id=recommendation_id(
                    dataset, ctx.member.member_id, pid, asset.asset_id
                ),
                item_kind=ItemKind.KNOWLEDGE,
                project_id=pid,
                target_ref=asset.asset_id,
                title=asset.name,
                item_label=ASSET_LABEL[asset.kind.value],
                reuse_status=asset.reuse_rights.value,
                reason_codes=tuple(codes),
                reason_text=" ".join(REASON_TEXT[c].format(task=task.title) for c in codes),
                task_id=task.task_id,
                task_title=task.title,
                evidence=(_evidence(source),),
                expires_at=_expiry(asset.valid_until, source.valid_until),
            )
        )
    order = {t.task_id: i for i, t in enumerate(tasks)}
    return sorted(found, key=lambda r: (order.get(r.task_id or "", len(order)), r.target_ref))


def _onboarding(dataset: TciDataset, ctx: MemberContext) -> list[Recommendation]:
    joined = ctx.membership.joined_on
    if not joined <= dataset.as_of <= joined + timedelta(days=ONBOARDING_DAYS):
        return []
    pid = ctx.project.project_id
    found: list[Recommendation] = []
    for ref in ctx.project.must_read_refs:
        source = usable_source(dataset, ref, pid)
        if source is None:
            continue
        found.append(
            Recommendation(
                recommendation_id=recommendation_id(dataset, ctx.member.member_id, pid, ref),
                item_kind=ItemKind.WORK,
                project_id=pid,
                target_ref=ref,
                title=source.title,
                item_label="必読資料",
                reuse_status=None,
                reason_codes=(ReasonCode.PROJECT_ONBOARDING,),
                reason_text=REASON_TEXT[ReasonCode.PROJECT_ONBOARDING],
                task_id=None,
                task_title=None,
                evidence=(_evidence(source),),
                expires_at=source.valid_until,
            )
        )
    return found


def all_recommendations(dataset: TciDataset, ctx: MemberContext) -> tuple[Recommendation, ...]:
    """Everything this member may be shown for this project, before the display limit."""
    tasks = _my_tasks(dataset, ctx)
    return tuple(_onboarding(dataset, ctx) + _knowledge(dataset, ctx, tasks))


def explain(dataset: TciDataset, rec: Recommendation) -> Explanation:
    why = (
        f"何が: {rec.item_label}「{rec.title}」",
        f"なぜ: {rec.reason_text}",
        "誰に: あなた（この案件の参加者）に、あなたの担当から",
        f"いつ: {dataset.as_of.isoformat()} 時点",
        "どの情報に基づいて: " + "、".join(f"{e.title}（版 {e.version}）" for e in rec.evidence),
    )
    unknown = ("資料の中身が今の作業に合うかは、出典を開いて確認してください。",)
    return Explanation(
        recommendation=rec,
        why=why,
        unknown_fields=unknown if rec.item_kind is ItemKind.KNOWLEDGE else (),
        policy_version=dataset.policy_version,
        as_of=dataset.as_of,
    )


def asset_library(dataset: TciDataset, actor_id: str) -> AssetLibrary:
    """Assets the member may reuse, in the projects they belong to (UI-26).

    The same checks as a recommendation: the asset's project is one of theirs, reuse is permitted,
    the purpose is Team Context, it has not expired, and its source is usable. Anything else is
    left out entirely, so neither its existence nor a count of it can be read here. The order is
    fixed (project, kind, name, id): nothing is ranked by use or popularity.
    """
    member = next((m for m in dataset.members if m.member_id == actor_id), None)
    names = {p.project_id: p.name for p in dataset.projects}
    mine = {m.project_id for m in member.memberships} if member else set()
    found: list[LibraryAsset] = []
    for asset in dataset.assets:
        if asset.project_id not in mine or asset.project_id not in names:
            continue
        source = _asset_usable_for(dataset, asset, asset.project_id)
        if source is None:
            continue
        found.append(
            LibraryAsset(
                asset_id=asset.asset_id,
                project_id=asset.project_id,
                project_name=names[asset.project_id],
                name=asset.name,
                kind=asset.kind,
                item_label=ASSET_LABEL[asset.kind.value],
                reuse_status=asset.reuse_rights.value,
                evidence=_evidence(source),
                expires_at=_expiry(asset.valid_until, source.valid_until),
            )
        )
    found.sort(key=lambda a: (a.project_id, a.kind.value, a.name, a.asset_id))
    return AssetLibrary(
        items=tuple(found), policy_version=dataset.policy_version, as_of=dataset.as_of
    )
