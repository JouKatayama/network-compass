"""S6 Re:Align First: keep today's members and change how they work (ADR-013, PROS-FR-018)."""

import hashlib
from datetime import date

from app.tste.domain.assemble import assemble
from app.tste.domain.assets import (
    AssetAvailability,
    AssetFit,
    blocked_ref,
    fits_for_open_skills,
)
from app.tste.domain.dataset import TsteDataset
from app.tste.domain.enums import AcceptanceStatus, AssetKind
from app.tste.domain.explain import build_explanation
from app.tste.domain.metrics import compute_metrics
from app.tste.domain.models import SupportRequest
from app.tste.domain.proposal import TeamProposal
from app.tste.domain.reason_codes import REASON_CATALOG, ReasonCode
from app.tste.domain.scenario import (
    BlockedAsset,
    EffectDirection,
    ExpectedEffect,
    Intervention,
    InterventionKind,
    InterventionOwner,
    InterventionStatus,
    ObjectiveMetrics,
    OperatingImprovement,
    Scenario,
    ScenarioPurpose,
    SearchConfig,
    UnavailablePurpose,
)

_TOPIC_KIND = {
    "同期時間": (InterventionKind.SYNC_WINDOW, InterventionOwner.TEAM),
    "本人申告の働き方": (InterventionKind.SYNC_WINDOW, InterventionOwner.TEAM),
    "決定の記録": (InterventionKind.DECISION_LOG, InterventionOwner.PL),
    "依存関係": (InterventionKind.DEFINITION_OF_DONE, InterventionOwner.PL),
    "レビュー枠": (InterventionKind.REVIEW_CADENCE, InterventionOwner.REVIEWER),
    "支援関係": (InterventionKind.ASSIGN_REVIEWER, InterventionOwner.REVIEWER),
}

# Direction only. Nothing here has been measured, so every effect is a hypothesis.
_EFFECTS: dict[InterventionKind, tuple[str, EffectDirection]] = {
    InterventionKind.DECISION_LOG: ("rework_hours", EffectDirection.IMPROVE),
    InterventionKind.DEFINITION_OF_DONE: ("rework_hours", EffectDirection.IMPROVE),
    InterventionKind.SYNC_WINDOW: ("coordination_wait", EffectDirection.IMPROVE),
    InterventionKind.REVIEW_CADENCE: ("review_wait_time", EffectDirection.IMPROVE),
    InterventionKind.ASSIGN_REVIEWER: ("review_wait_time", EffectDirection.IMPROVE),
    InterventionKind.MENTOR_REVIEW: ("skill_gap_risk", EffectDirection.IMPROVE),
    InterventionKind.APPROVED_AGENT: ("duplicate_work_hours", EffectDirection.IMPROVE),
    InterventionKind.ASSET_REUSE: ("duplicate_work_hours", EffectDirection.IMPROVE),
}
_REVIEWER_LOAD = ("reviewer_time_commitment", EffectDirection.WORSEN)


def unavailable(code: ReasonCode, detail: str) -> UnavailablePurpose:
    return UnavailablePurpose(
        purpose=ScenarioPurpose.REALIGN,
        reason_code=code,
        detail=detail,
        safe_alternatives=REASON_CATALOG[code].safe_alternatives,
    )


def _interventions(
    dataset: TsteDataset,
    improvement: OperatingImprovement,
    support_plan: tuple[SupportRequest, ...],
) -> tuple[Intervention, ...]:
    items: list[Intervention] = []

    def add(
        kind: InterventionKind,
        summary: str,
        rationale: str,
        owner: InterventionOwner,
        status: InterventionStatus,
        *,
        role_id: str | None = None,
        hours: float | None = None,
    ) -> None:
        items.append(
            Intervention(
                intervention_id=f"{kind.value}-{len(items) + 1}",
                kind=kind,
                summary=summary,
                rationale=rationale,
                owner=owner,
                status=status,
                role_id=role_id,
                effort_hours_per_week=hours,
            )
        )

    for action in improvement.actions:
        mapped = _TOPIC_KIND.get(action.topic)
        if mapped is None:
            continue
        kind, owner = mapped
        needs_acceptance = kind is InterventionKind.ASSIGN_REVIEWER
        add(
            kind,
            action.action,
            action.rationale,
            owner,
            InterventionStatus.PENDING_ACCEPTANCE
            if needs_acceptance
            else InterventionStatus.PROPOSED,
        )
    if not any(i.kind is InterventionKind.DECISION_LOG for i in items):
        add(
            InterventionKind.DECISION_LOG,
            "合意事項と決定理由を1か所に記録し、後から確認できるようにする",
            "決定の経緯が残らないと、認識相違が手戻りになりやすい",
            InterventionOwner.PL,
            InterventionStatus.PROPOSED,
        )
    roles = {r.role_id: r for r in dataset.roles}
    for assignment in improvement.base_assignments:
        role = roles[assignment.role_id]
        add(
            InterventionKind.DEFINITION_OF_DONE,
            f"「{role.title}」の完了条件（DoD）を文書化し、チームで合意する",
            "完了の基準が曖昧だと、レビューのやり直しが起きやすい",
            InterventionOwner.PL,
            InterventionStatus.PROPOSED,
            role_id=role.role_id,
        )
    offers = {o.offer_id: o for o in dataset.support_offers}
    names = {p.person_id: p.pseudonym for p in dataset.persons}
    for request in support_plan:
        accepted = request.acceptance_status is AcceptanceStatus.ACCEPTED
        expert = names[offers[request.offer_id].expert_person_id]
        add(
            InterventionKind.MENTOR_REVIEW,
            f"{expert} による「{roles[request.role_id].title}」の支援"
            f"（週{request.hours_per_week:g}時間）",
            "必須のスキル・レビューを、承諾を得た支援者で補う",
            InterventionOwner.EXPERT,
            InterventionStatus.CONFIRMED if accepted else InterventionStatus.PENDING_ACCEPTANCE,
            role_id=request.role_id,
            hours=request.hours_per_week,
        )
    return tuple(items)


def _asset_interventions(
    dataset: TsteDataset, fits: tuple[AssetFit, ...], start: int
) -> tuple[tuple[Intervention, ...], tuple[BlockedAsset, ...]]:
    titles = {r.role_id: r.title for r in dataset.roles}
    items: list[Intervention] = []
    blocked: dict[str, BlockedAsset] = {}
    for fit in fits:
        if fit.availability is AssetAvailability.BLOCKED:
            ref = blocked_ref(fit.asset.asset_id)
            blocked.setdefault(ref, BlockedAsset(ref=ref))
            continue
        agent = fit.asset.kind is AssetKind.AGENT
        usable = fit.availability is AssetAvailability.USABLE
        title = titles[fit.role_id]
        use = f"{fit.asset.name} を「{title}」の {fit.skill_id} の補助に使う" + (
            "（下書きのみ。内容は担当者がレビューする）" if agent else "（参考にして再利用する）"
        )
        why = (
            "根拠が不足・未確認のスキルを、再利用できる資産で補う。資格や担当者の代わりにはならない"
        )
        if not usable:
            why += (
                "。再利用の承認が必要で、承認前は使えない"
                if fit.availability is AssetAvailability.REQUIRES_APPROVAL
                else "。再利用の可否が未確認で、確認前は使えない"
            )
        kind = InterventionKind.APPROVED_AGENT if agent else InterventionKind.ASSET_REUSE
        items.append(
            Intervention(
                intervention_id=f"{kind.value}-{start + len(items) + 1}",
                kind=kind,
                summary=use,
                rationale=why,
                owner=InterventionOwner.TEAM,
                status=InterventionStatus.PROPOSED
                if usable
                else InterventionStatus.PENDING_APPROVAL,
                role_id=fit.role_id,
            )
        )
    return tuple(items), tuple(blocked.values())


def _effects(interventions: tuple[Intervention, ...]) -> tuple[ExpectedEffect, ...]:
    seen: dict[str, ExpectedEffect] = {}
    for item in interventions:
        metric, direction = _EFFECTS[item.kind]
        seen.setdefault(metric, ExpectedEffect(metric=metric, direction=direction))
    if any(
        i.kind in (InterventionKind.REVIEW_CADENCE, InterventionKind.ASSIGN_REVIEWER)
        for i in interventions
    ):
        seen.setdefault(
            _REVIEWER_LOAD[0], ExpectedEffect(metric=_REVIEWER_LOAD[0], direction=_REVIEWER_LOAD[1])
        )
    return tuple(seen.values())


def _scenario_id(team: TeamProposal, interventions: tuple[Intervention, ...]) -> str:
    people = "|".join(
        f"{a.role_id}={a.person_id}"
        for a in sorted(team.assignments, key=lambda a: (a.role_id, a.person_id))
    )
    works = "|".join(
        f"{i.kind.value}:{i.role_id}:{i.status.value}:{i.summary}" for i in interventions
    )
    return f"S-{hashlib.sha256(f'realign|{people}|{works}'.encode()).hexdigest()[:8].upper()}"


def build_realign(
    dataset: TsteDataset,
    team: TeamProposal | None,
    improvement: OperatingImprovement | None,
    as_of: date,
    config: SearchConfig,
    others: list[tuple[str, ObjectiveMetrics]],
) -> Scenario | UnavailablePurpose:
    if team is None or improvement is None:
        return unavailable(
            ReasonCode.NO_BASELINE_TEAM,
            "現行チームが登録されていないため、人員を変えない案を作れません",
        )
    excluded = {
        a.person_id
        for a in team.assignments
        for e in config.exclusions
        if e.person_id == a.person_id and e.role_id in (None, a.role_id)
    }
    if excluded:
        return unavailable(
            ReasonCode.INFEASIBLE_HARD_CONSTRAINT,
            "除外に指定した人が現行チームにいるため、人員を変えない案は成立しません",
        )
    assembled = assemble(dataset, team, as_of)
    if assembled.evaluation.failures:
        return unavailable(
            ReasonCode.INFEASIBLE_HARD_CONSTRAINT,
            "現行チームが必須条件を満たしていないため、運営の見直しだけでは成立しません",
        )
    metrics = compute_metrics(
        assembled.dataset,
        assembled.proposal,
        assembled.dataset.support_requests,
        assembled.evaluation,
        as_of,
    )
    peak_limit = config.policy.max_peak_utilization
    if peak_limit is not None and metrics.peak_utilization > peak_limit:
        return unavailable(
            ReasonCode.INFEASIBLE_HARD_CONSTRAINT,
            "現行チームのピーク稼働率が、設定した必須基準を超えています",
        )
    base = _interventions(assembled.dataset, improvement, assembled.support_plan)
    fits = fits_for_open_skills(assembled.dataset, assembled.evaluation, as_of)
    asset_items, blocked = _asset_interventions(assembled.dataset, fits, len(base))
    interventions = (*base, *asset_items)
    explanation = build_explanation(
        (ScenarioPurpose.REALIGN,),
        metrics,
        assembled.evaluation,
        assembled.support_plan,
        assembled.dataset,
        as_of,
        False,
        others,
    )
    notes = [
        f"{item.summary.split(' を「')[0]} の再利用権限が未確認（承認前は使えません）"
        for item in asset_items
        if item.status is InterventionStatus.PENDING_APPROVAL
    ]
    if blocked:
        notes.append(
            f"再利用が許可されていない資産が {len(blocked)} 件あり、"
            "利用できません（ASSET_NOT_PERMITTED）"
        )
    if notes:
        explanation = explanation.model_copy(
            update={"uncertainties": (*explanation.uncertainties, *dict.fromkeys(notes))}
        )
    return Scenario(
        scenario_id=_scenario_id(team, interventions),
        purposes=(ScenarioPurpose.REALIGN,),
        proposal=assembled.proposal,
        support_plan=assembled.support_plan,
        evaluation=assembled.evaluation,
        metrics=metrics,
        explanation=explanation,
        interventions=interventions,
        expected_effects=_effects(interventions),
        blocked_assets=blocked,
    )
