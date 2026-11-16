"""Rule-template explanations (no LLM). Every statement derives from computed data (HC-T1)."""

from collections.abc import Callable
from datetime import date

from app.tste.domain.dataset import TsteDataset
from app.tste.domain.enums import AcceptanceStatus
from app.tste.domain.evaluation import ConstraintStatus, Evaluation
from app.tste.domain.models import SupportRequest
from app.tste.domain.scenario import Explanation, ObjectiveMetrics, ScenarioPurpose

TRADEOFF_TABLE = {
    ScenarioPurpose.DELIVERY: "経験者への集中が起きやすく、育成の機会は限られる",
    ScenarioPurpose.BALANCED: "同期調整の工数が増え、短期の効率と競合する可能性がある",
    ScenarioPurpose.GROWTH: "Mentor の負荷が増え、立上げ期の生産性が下がる可能性がある",
    ScenarioPurpose.REALIGN: "新しい進め方がチームに定着するまで、調整とレビューの時間が必要になる",
    ScenarioPurpose.OPPORTUNITY: "紹介・調整の手間がかかり、承諾前の支援は確定扱いにできない",
    ScenarioPurpose.RESILIENCE: "副担当との引継ぎ準備に時間がかかり、平常時は冗長に見える",
}

# (label, getter, True when a smaller value is better)
_COMPARED: tuple[tuple[str, Callable[[ObjectiveMetrics], float], bool], ...] = (
    ("検証済みスキル充足率", lambda m: m.verified_skill_coverage, False),
    ("確認待ち・承認待ちの件数", lambda m: float(m.unconfirmed_items), True),
    ("ピーク稼働率", lambda m: m.peak_utilization, True),
    ("拠点をまたぐ依存の数", lambda m: float(m.cross_location_dependencies), True),
    ("兼務している人数", lambda m: float(m.multi_role_people), True),
    ("Stretch の Role 数", lambda m: float(m.stretch_roles), False),
    ("承諾待ちの支援工数(h/週)", lambda m: m.support_hours_pending, True),
)


def _why(purpose: ScenarioPurpose, m: ObjectiveMetrics) -> str:
    if purpose is ScenarioPurpose.DELIVERY:
        return (
            "必須 Role の充足と検証済み Evidence を優先した案です"
            f"（検証済みスキル充足率 {m.verified_skill_coverage:.0%}、"
            f"確認待ち {m.unconfirmed_items} 件）"
        )
    if purpose is ScenarioPurpose.BALANCED:
        return (
            "稼働の偏りと拠点をまたぐ依存を抑えた案です"
            f"（ピーク稼働率 {m.peak_utilization:.0%}、"
            f"拠点をまたぐ依存 {m.cross_location_dependencies} 件）"
        )
    if purpose is ScenarioPurpose.OPPORTUNITY:
        return (
            "チーム外の Expert の支援や、再利用できる資産を取り込んだ案です"
            f"（承諾待ちの支援工数 {m.support_hours_pending:g}h/週、"
            f"確認待ち {m.unconfirmed_items} 件）"
        )
    if purpose is ScenarioPurpose.RESILIENCE:
        return (
            "誰かが不在でも引き継げるよう、Role ごとに副担当を置ける案です"
            f"（兼務している人数 {m.multi_role_people} 人）"
        )
    if purpose is ScenarioPurpose.REALIGN:
        return (
            "人員は今のまま、役割・完了条件・レビュー・決定の記録を見直す案です"
            f"（確認待ち {m.unconfirmed_items} 件、"
            f"拠点をまたぐ依存 {m.cross_location_dependencies} 件）"
        )
    return (
        "本人が公開した Stretch 希望を、レビュー付きで組み込んだ案です"
        f"（Stretch の Role {m.stretch_roles} 件、公開された希望 {m.disclosed_stretch_wishes} 件）"
    )


def _benefits(purpose: ScenarioPurpose, m: ObjectiveMetrics) -> list[str]:
    if purpose is ScenarioPurpose.DELIVERY:
        return ["必須 Role をすべて充足", f"検証済みスキル充足率 {m.verified_skill_coverage:.0%}"]
    if purpose is ScenarioPurpose.BALANCED:
        return [
            f"ピーク稼働率 {m.peak_utilization:.0%} に抑制",
            f"兼務している人数 {m.multi_role_people} 人",
        ]
    if purpose is ScenarioPurpose.OPPORTUNITY:
        return ["専門家・既存資産へのアクセスが広がる", "他案件で培った知見を活用できる"]
    if purpose is ScenarioPurpose.RESILIENCE:
        return ["欠員時に引き継げる体制になる", "特定の人への依存を減らせる"]
    if purpose is ScenarioPurpose.REALIGN:
        return ["人員を変えずに実行できる", "効果は仮説であり、実施後に測定して確認する"]
    return ["専門経験を段階的に得る機会", "必須のレビュー体制を計画に含める"]


def _uncertainties(
    evaluation: Evaluation,
    support_plan: tuple[SupportRequest, ...],
    dataset: TsteDataset,
    provisional: bool,
) -> list[str]:
    offers = {o.offer_id: o for o in dataset.support_offers}
    names = {p.person_id: p.pseudonym for p in dataset.persons}
    items = [
        r.message
        for r in evaluation.results
        if r.status in (ConstraintStatus.PENDING_CONFIRMATION, ConstraintStatus.REQUIRES_APPROVAL)
    ]
    items += [
        f"{names[offers[r.offer_id].expert_person_id]} の支援承諾が未取得"
        f"（{r.hours_per_week:g}h/週は確定工数に含めない）"
        for r in dataset.support_requests
        if r.acceptance_status is AcceptanceStatus.PENDING and r.role_id in _roles_of(evaluation)
    ]
    if provisional:
        items.append("探索が時間内に完了していないため暫定案です（最適性は保証されません）")
    items.append("探索範囲は限定的です。全体最適や将来の成果は保証しません")
    return list(dict.fromkeys(items))


def _roles_of(evaluation: Evaluation) -> set[str]:
    return {c.role_id for c in evaluation.coverage if c.assignee_id is not None}


def _differences(own: ObjectiveMetrics, others: list[tuple[str, ObjectiveMetrics]]) -> list[str]:
    lines: list[str] = []
    for other_id, other in others:
        for label, getter, smaller_is_better in _COMPARED:
            mine, theirs = getter(own), getter(other)
            if mine == theirs:
                continue
            better = mine < theirs if smaller_is_better else mine > theirs
            verdict = "有利" if better else "不利"
            lines.append(f"{other_id} と比べて{label}が{verdict}（{mine:g} / {theirs:g}）")
    if others and not lines:
        lines.append("指標上の差はありません（担当者の組合せのみが異なります）")
    return lines


def build_explanation(
    purposes: tuple[ScenarioPurpose, ...],
    metrics: ObjectiveMetrics,
    evaluation: Evaluation,
    support_plan: tuple[SupportRequest, ...],
    dataset: TsteDataset,
    as_of: date,
    provisional: bool,
    others: list[tuple[str, ObjectiveMetrics]],
) -> Explanation:
    tradeoffs = [f"想定されるトレードオフ: {TRADEOFF_TABLE[p]}" for p in purposes]
    if metrics.support_hours_pending:
        tradeoffs.append(f"支援者の追加レビュー工数 {metrics.support_hours_pending:g}h/週が必要")
    if metrics.distinct_locations > 1:
        tradeoffs.append(f"{metrics.distinct_locations} 拠点にまたがるため同期の調整が必要")
    refs = sorted({ref for r in evaluation.results for ref in r.evidence_refs})
    return Explanation(
        why_selected=tuple(_why(p, metrics) for p in purposes),
        benefits=tuple(dict.fromkeys(b for p in purposes for b in _benefits(p, metrics))),
        tradeoffs=tuple(tradeoffs),
        uncertainties=tuple(_uncertainties(evaluation, support_plan, dataset, provisional)),
        differences_from_other_scenarios=tuple(_differences(metrics, others)),
        evidence_refs=tuple(refs),
        data_as_of=as_of,
    )
