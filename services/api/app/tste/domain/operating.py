"""Collaboration-only improvements: same members, better working agreements (FR-037, AT-06)."""

from datetime import date

from app.tste.domain.assemble import assemble
from app.tste.domain.dataset import TsteDataset
from app.tste.domain.enums import CollaborationNeed, Purpose
from app.tste.domain.metrics import compute_metrics, covering_window
from app.tste.domain.models import WorkContext
from app.tste.domain.proposal import TeamProposal
from app.tste.domain.scenario import OperatingImprovement, WorkContextAction


def improve_work_context(
    dataset: TsteDataset, team: TeamProposal, as_of: date
) -> OperatingImprovement:
    assembled = assemble(dataset, team, as_of)
    friction = compute_metrics(
        assembled.dataset, team, assembled.dataset.support_requests, assembled.evaluation, as_of
    )
    roles = {r.role_id: r for r in dataset.roles}
    persons = {p.person_id: p for p in dataset.persons}
    contexts: dict[str, WorkContext] = {}
    for assignment in team.assignments:
        window = covering_window(dataset, assignment.person_id, roles[assignment.role_id])
        if window is not None:
            contexts.setdefault(assignment.person_id, window.work_context)

    actions: list[WorkContextAction] = []
    if friction.distinct_locations > 1:
        places = "・".join(sorted({c.location for c in contexts.values()}))
        if friction.min_core_overlap_hours:
            actions.append(
                WorkContextAction(
                    topic="同期時間",
                    action="全員のコアタイムが重なる時間帯を、週次の同期ミーティングに固定する",
                    rationale=(
                        f"{places}にまたがり、最短の重複は{friction.min_core_overlap_hours:g}時間"
                    ),
                )
            )
        else:
            actions.append(
                WorkContextAction(
                    topic="同期時間",
                    action="コアタイムが重ならないため、文書中心の非同期運用と短い定例を併用する",
                    rationale=f"{places}にまたがり、全員が重なる時間帯がない",
                )
            )
        actions.append(
            WorkContextAction(
                topic="決定の記録",
                action="合意事項と決定理由を1か所に記録し、認識相違を後から確認できるようにする",
                rationale="拠点間の連絡がチャットに偏ると、認識相違が手戻りになりやすい",
            )
        )
    assigned = {a.role_id: a for a in team.assignments}
    for task in dataset.tasks:
        if task.role_id not in assigned:
            continue
        for dependency in task.dependency_ids:
            upstream = next((t for t in dataset.tasks if t.task_id == dependency), None)
            if upstream is None or upstream.role_id not in assigned:
                continue
            here = contexts.get(assigned[task.role_id].person_id)
            there = contexts.get(assigned[upstream.role_id].person_id)
            if here and there and here.location != there.location:
                actions.append(
                    WorkContextAction(
                        topic="依存関係",
                        action=(
                            f"「{upstream.title}」から「{task.title}」への引き継ぎ条件と"
                            "レビュー依頼の期限を事前に決める"
                        ),
                        rationale=f"担当の拠点が異なる（{there.location} → {here.location}）",
                    )
                )
    for assignment in team.assignments:
        role = roles[assignment.role_id]
        if role.required_review_touchpoints_per_week:
            actions.append(
                WorkContextAction(
                    topic="レビュー枠",
                    action=(
                        f"「{role.title}」のレビュー枠を週{role.required_review_touchpoints_per_week}回、"
                        "固定の時間帯で設ける"
                    ),
                    rationale="Role が定期的なレビュー接点を必要としている",
                )
            )
    for preference in dataset.preferences:
        usable = preference.is_usable_for(Purpose.SCENARIO_COMPARISON, as_of)
        on_team = any(a.person_id == preference.person_id for a in team.assignments)
        if (
            usable
            and on_team
            and CollaborationNeed.SYNC_MEETING_NEEDED in preference.collaboration_needs
        ):
            actions.append(
                WorkContextAction(
                    topic="本人申告の働き方",
                    action=(
                        f"{persons[preference.person_id].pseudonym} が申告した"
                        "同期会議の機会を確保する"
                    ),
                    rationale="本人が公開した働き方の条件",
                )
            )
    # Pair each member who needs review with an authorised reviewer already on the team.
    approvers = [p for p in team.assignments if persons[p.person_id].can_serve_as_approver]
    for assignment in team.assignments:
        if (
            roles[assignment.role_id].required_review_touchpoints_per_week
            and not persons[assignment.person_id].can_serve_as_approver
            and approvers
        ):
            reviewer = persons[approvers[0].person_id]
            actions.append(
                WorkContextAction(
                    topic="支援関係",
                    action=(
                        f"{reviewer.pseudonym} を「{roles[assignment.role_id].title}」の"
                        "レビュー相手として明示する"
                    ),
                    rationale="レビュー権限を持つメンバーが同じチームにいる",
                )
            )
    return OperatingImprovement(
        base_assignments=team.assignments,
        friction=friction,
        actions=tuple(actions),
    )
