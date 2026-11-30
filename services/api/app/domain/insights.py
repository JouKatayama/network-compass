"""Insights for the person themself (「気づき」): a way forward from what their own records show.

Each insight starts from the person's own records, says why it is shown, and points to one existing
screen where they can act. It predicts nothing about the person, scores nothing, compares nobody
and is never shown to anyone else (HC-R1, HC-R2, HC-R4). Nothing is stored: not that an insight was
shown, not that it was followed (HC-R3). Pure and deterministic.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from app.domain.entities import PersonSkill
from app.domain.network_gap_engine import NetworkGapReport

MAX_INSIGHTS = 3

NOTICE = (
    "気づきは、あなたの記録からだけ作っています。あなた以外には表示されず、"
    "評価や配置には使われません。見たことも、記録しません。"
)


class InsightKind(StrEnum):
    ORG_BRIDGE = "ORG_BRIDGE"
    SKILL_VISIBILITY = "SKILL_VISIBILITY"


class ActionKind(StrEnum):
    PEOPLE_SEARCH = "PEOPLE_SEARCH"
    SETTINGS_SKILLS = "SETTINGS_SKILLS"


@dataclass(frozen=True, slots=True)
class InsightAction:
    kind: ActionKind
    label: str
    organization_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class Insight:
    insight_id: str
    kind: InsightKind
    headline: str
    basis: str
    action: InsightAction


def build_insights(
    gaps: NetworkGapReport, own_skills: Sequence[PersonSkill]
) -> tuple[Insight, ...]:
    """Organisation bridges first, in the gap analysis' order, then skill visibility."""
    found: list[Insight] = []
    for gap in gaps.gaps:
        if gap.gap_type != "ORG_DIVERSITY" or gap.organization_id is None:
            continue
        if gap.organization_name is None:
            continue
        found.append(
            Insight(
                insight_id=f"org_bridge:{gap.organization_id}",
                kind=InsightKind.ORG_BRIDGE,
                headline=f"{gap.organization_name}の人とも、つながりを広げられます",
                basis=(
                    "あなたが記録したつながりに、この本部の人がまだいないためです。"
                    "つながりがないことは、あなたの評価とは関係ありません。"
                ),
                action=InsightAction(
                    kind=ActionKind.PEOPLE_SEARCH,
                    label=f"{gap.organization_name}のメンバーを探す",
                    organization_id=gap.organization_id,
                ),
            )
        )
    if own_skills and not any(s.is_public for s in own_skills):
        found.append(
            Insight(
                insight_id="skill_visibility",
                kind=InsightKind.SKILL_VISIBILITY,
                headline="スキルを公開すると、教えてほしい人に見つけてもらえます",
                basis=(
                    "プロフィールにスキルがありますが、すべて非公開です。"
                    "公開するかどうかは、あなたが決めます。公開しなくても不利益はなく、"
                    "いつでも非公開に戻せます。"
                ),
                action=InsightAction(
                    kind=ActionKind.SETTINGS_SKILLS, label="スキルの公開設定を開く"
                ),
            )
        )
    return tuple(found[:MAX_INSIGHTS])
