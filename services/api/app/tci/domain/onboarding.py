"""A member's first 30 days on a project, worked out from the project's own sources. Pure.

The plan is a checklist the member keeps for themself. Each project item exists because a usable
source says something about it (the goal, a required document, a role, a task, how review works, a
decision); an item with no usable source is not listed. Nothing here scores, ranks or reports on
the person, and a member's checks are read back only for that member. The days are counted from the
day they joined the project, and the plan says plainly which of its parts is today's.
"""

import hashlib
from collections.abc import Collection, Sequence
from datetime import date
from enum import StrEnum
from typing import Annotated

from pydantic import StringConstraints

from app.tci.domain.base import Identifier, TciModel, Text
from app.tci.domain.context import MemberContext, usable_source
from app.tci.domain.models import TciDataset
from app.tci.domain.views import (
    SHADOW_DISCLAIMER,
    SYNTHETIC_DISCLAIMER,
    EvidenceRef,
)

# A member may add this many items of their own to one project. The limit keeps it a checklist.
MAX_OWN_ITEMS = 10
WINDOW_DAYS = 30

PRIVATE_NOTE = (
    "このチェックは、あなただけのものです。PL・管理者を含め、ほかの人には見えず、"
    "評価や配置には使われません。"
)
EMPTY_PHASE = "この期間の項目は、あなたが決めます。下から足せます。"


class PhaseId(StrEnum):
    DAYS_1_3 = "days_1_3"
    DAYS_4_7 = "days_4_7"
    DAYS_8_14 = "days_8_14"
    DAYS_15_30 = "days_15_30"


PHASE_DAYS: dict[PhaseId, tuple[int, int]] = {
    PhaseId.DAYS_1_3: (1, 3),
    PhaseId.DAYS_4_7: (4, 7),
    PhaseId.DAYS_8_14: (8, 14),
    PhaseId.DAYS_15_30: (15, WINDOW_DAYS),
}

# An item id is a short word, and for something that comes from a record, a fixed-length digest of
# that record's id. It never holds a record's own id, so it is safe in a path and never ambiguous.
ItemId = Annotated[str, StringConstraints(pattern=r"^[a-z]+(-[0-9a-f]{12,16})?$")]
OwnItemId = Annotated[str, StringConstraints(pattern=r"^own-[0-9a-f]{16}$")]
OwnText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class ItemOrigin(StrEnum):
    PROJECT = "project"
    OWN = "own"


class OwnItem(TciModel):
    item_id: OwnItemId
    phase: PhaseId
    text: OwnText


class OwnItemBody(TciModel):
    phase: PhaseId
    text: OwnText


class CheckBody(TciModel):
    done: bool


class PlanItem(TciModel):
    item_id: ItemId
    origin: ItemOrigin
    label: Text
    detail: Text | None = None
    evidence: tuple[EvidenceRef, ...] = ()
    done: bool = False


class PlanPhase(TciModel):
    phase: PhaseId
    first_day: int
    last_day: int
    current: bool
    items: tuple[PlanItem, ...]
    note: str | None = None


class OnboardingPlan(TciModel):
    project_id: Identifier
    project_name: Text
    joined_on: date
    day_number: int | None
    within_window: bool
    phases: tuple[PlanPhase, ...]
    own_items_left: int
    policy_version: Identifier
    as_of: date
    note: str = PRIVATE_NOTE
    access_scope: str = "self_only"
    data_class: str = "synthetic"
    mode: str = "shadow"
    disclaimer: str = f"{SYNTHETIC_DISCLAIMER}{SHADOW_DISCLAIMER}"


def _digest(prefix: str, record_id: str) -> str:
    return f"{prefix}-{hashlib.sha256(record_id.encode('utf-8')).hexdigest()[:12]}"


def _evidence(dataset: TciDataset, project_id: str, source_ref: str) -> tuple[EvidenceRef, ...]:
    source = usable_source(dataset, source_ref, project_id)
    if source is None:
        return ()
    return (
        EvidenceRef(
            source_ref=source.source_ref,
            title=source.title,
            version=source.version,
            updated_at=source.updated_at,
        ),
    )


def _project_items(
    dataset: TciDataset, ctx: MemberContext
) -> tuple[tuple[PhaseId, str, str, str | None, tuple[EvidenceRef, ...]], ...]:
    """(phase, item id, label, detail, evidence), in a fixed order. Only what a source supports."""
    pid = ctx.project.project_id
    project = ctx.project
    found: list[tuple[PhaseId, str, str, str | None, tuple[EvidenceRef, ...]]] = []

    def add(
        phase: PhaseId,
        item_id: str,
        label: str,
        detail: str | None,
        source_ref: str,
    ) -> None:
        evidence = _evidence(dataset, pid, source_ref)
        if evidence:
            found.append((phase, item_id, label, detail, evidence))

    first = PhaseId.DAYS_1_3
    add(first, "goal", "案件の目的を読む", None, project.goal_source_ref)
    add(first, "context", "案件の背景を読む", None, project.context_source_ref)
    for ref in project.must_read_refs:
        source = usable_source(dataset, ref, pid)
        if source is not None:
            add(first, _digest("must", ref), "必読資料を読む", source.title, ref)
    roles = {r.role_id: r for r in dataset.roles if r.project_id == pid}
    for role_id in ctx.membership.role_ids:
        role = roles.get(role_id)
        if role is not None:
            add(
                first, _digest("role", role_id), "自分の役割を確認する", role.title, role.source_ref
            )

    second = PhaseId.DAYS_4_7
    tasks = {t.task_id: t for t in dataset.tasks if t.project_id == pid}
    for task_id in ctx.membership.task_ids:
        task = tasks.get(task_id)
        if task is not None:
            add(
                second,
                _digest("task", task_id),
                "担当タスクを確認する",
                task.title,
                task.source_ref,
            )
    add(second, "review", "レビューの方法を確認する", None, project.review_source_ref)

    third = PhaseId.DAYS_8_14
    for decision in project.decisions:
        add(
            third,
            _digest("decision", decision.decision_id),
            "決まっていることを確認する",
            decision.text,
            decision.source_ref,
        )
    return tuple(found)


def current_phase(day_number: int | None) -> PhaseId | None:
    if day_number is None:
        return None
    for phase, (first, last) in PHASE_DAYS.items():
        if first <= day_number <= last:
            return phase
    return None


def build_plan(
    dataset: TciDataset,
    ctx: MemberContext,
    own: Sequence[OwnItem],
    checked: Collection[str],
) -> OnboardingPlan:
    joined = ctx.membership.joined_on
    number = (dataset.as_of - joined).days + 1
    day_number = number if number >= 1 else None
    now = current_phase(day_number)
    project_items = _project_items(dataset, ctx)
    phases: list[PlanPhase] = []
    for phase, (first, last) in PHASE_DAYS.items():
        items = [
            PlanItem(
                item_id=item_id,
                origin=ItemOrigin.PROJECT,
                label=label,
                detail=detail,
                evidence=evidence,
                done=item_id in checked,
            )
            for p, item_id, label, detail, evidence in project_items
            if p is phase
        ]
        items += [
            PlanItem(
                item_id=o.item_id,
                origin=ItemOrigin.OWN,
                label=o.text,
                done=o.item_id in checked,
            )
            for o in own
            if o.phase is phase
        ]
        phases.append(
            PlanPhase(
                phase=phase,
                first_day=first,
                last_day=last,
                current=phase is now,
                items=tuple(items),
                note=None if items else EMPTY_PHASE,
            )
        )
    return OnboardingPlan(
        project_id=ctx.project.project_id,
        project_name=ctx.project.name,
        joined_on=joined,
        day_number=day_number,
        within_window=day_number is not None and day_number <= WINDOW_DAYS,
        phases=tuple(phases),
        own_items_left=max(0, MAX_OWN_ITEMS - len(own)),
        policy_version=dataset.policy_version,
        as_of=dataset.as_of,
    )


def item_ids(plan: OnboardingPlan) -> frozenset[str]:
    return frozenset(item.item_id for phase in plan.phases for item in phase.items)
