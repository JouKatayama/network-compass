"""Dynamic re-planning: apply a change event, then show what it breaks and what could fix it.

Nothing here decides anything. It re-runs the same deterministic checks on changed inputs and
reports the difference (FR-042, AT-05).
"""

from datetime import date
from enum import StrEnum
from typing import Self

from pydantic import Field, model_validator

from app.tste.domain.assets import is_visible
from app.tste.domain.base import TsteModel
from app.tste.domain.constraints import qualified_review_offers, qualified_skill_offers
from app.tste.domain.dataset import TsteDataset
from app.tste.domain.edit import TeamEditResult, evaluate_team
from app.tste.domain.enums import (
    AcceptanceStatus,
    EvidenceLevel,
    Purpose,
    ReuseRights,
    Severity,
    SupportType,
)
from app.tste.domain.evaluation import ConstraintStatus, SkillCoverageStatus
from app.tste.domain.models import (
    Identifier,
    SharedPreference,
    SkillId,
    SkillRequirement,
    Text,
)
from app.tste.domain.operating import improve_work_context
from app.tste.domain.proposal import TeamProposal
from app.tste.domain.scenario import OperatingImprovement


class EventType(StrEnum):
    MEMBER_UNAVAILABLE = "member_unavailable"
    DEMAND_SURGE = "demand_surge"
    LOCATION_CHANGE = "location_change"
    STRETCH_WISH = "stretch_wish"
    COORDINATION_ISSUE = "coordination_issue"
    # ADR-013 slice 2
    REVIEWER_UNAVAILABLE = "reviewer_unavailable"
    SYNCHRONOUS_WINDOW = "synchronous_window"
    SKILL_EVIDENCE_STALE = "skill_evidence_stale"
    MENTOR_PENDING = "mentor_pending"
    ASSET_REUSE_PERMISSION_MISSING = "asset_reuse_permission_missing"


class ReplanEvent(TsteModel):
    event_type: EventType
    person_id: Identifier | None = None
    role_id: Identifier | None = None
    extra_hours_per_week: float = Field(default=0, ge=0, le=60)
    extra_skill_id: SkillId | None = None
    extra_skill_min_level: EvidenceLevel = EvidenceLevel.L2
    extra_review_touchpoints: int = Field(default=0, ge=0, le=20)
    new_location: Text | None = None
    skill_ids: tuple[SkillId, ...] = ()
    offer_id: Identifier | None = None
    asset_id: Identifier | None = None
    core_hours_start: int | None = Field(default=None, ge=0, le=23)
    core_hours_end: int | None = Field(default=None, ge=1, le=24)

    @model_validator(mode="after")
    def _required_fields(self) -> Self:
        needs_person = {
            EventType.MEMBER_UNAVAILABLE,
            EventType.LOCATION_CHANGE,
            EventType.STRETCH_WISH,
            EventType.REVIEWER_UNAVAILABLE,
            EventType.SKILL_EVIDENCE_STALE,
        }
        if self.event_type in needs_person and self.person_id is None:
            raise ValueError(f"{self.event_type} requires person_id")
        if self.event_type is EventType.DEMAND_SURGE:
            if self.role_id is None:
                raise ValueError("demand_surge requires role_id")
            if not (
                self.extra_hours_per_week or self.extra_skill_id or self.extra_review_touchpoints
            ):
                raise ValueError("demand_surge must add hours, a skill, or review touchpoints")
        if self.event_type is EventType.LOCATION_CHANGE and self.new_location is None:
            raise ValueError("location_change requires new_location")
        if self.event_type is EventType.STRETCH_WISH and not self.skill_ids:
            raise ValueError("stretch_wish requires skill_ids")
        if self.event_type is EventType.SKILL_EVIDENCE_STALE and not self.skill_ids:
            raise ValueError("skill_evidence_stale requires skill_ids")
        if self.event_type is EventType.MENTOR_PENDING and self.offer_id is None:
            raise ValueError("mentor_pending requires offer_id")
        if self.event_type is EventType.ASSET_REUSE_PERMISSION_MISSING and not self.asset_id:
            raise ValueError("asset_reuse_permission_missing requires asset_id")
        if self.event_type is EventType.SYNCHRONOUS_WINDOW:
            if self.core_hours_start is None or self.core_hours_end is None:
                raise ValueError("synchronous_window requires core_hours_start and core_hours_end")
            if self.core_hours_end <= self.core_hours_start:
                raise ValueError("core_hours_end must be after core_hours_start")
        if self.extra_skill_min_level is EvidenceLevel.UNKNOWN:
            raise ValueError("extra_skill_min_level must be L1-L5")
        return self


# A fixed date long before any data date: the evidence is simply out of date.
STALE_SINCE = date(2000, 1, 1)


def _require(dataset: TsteDataset, event: ReplanEvent, as_of: date | None = None) -> None:
    if event.person_id and event.person_id not in {p.person_id for p in dataset.persons}:
        raise ValueError(f"unknown person_id in event: {event.person_id}")
    if event.role_id and event.role_id not in {r.role_id for r in dataset.roles}:
        raise ValueError(f"unknown role_id in event: {event.role_id}")
    if event.offer_id and event.offer_id not in {o.offer_id for o in dataset.support_offers}:
        raise ValueError(f"unknown offer_id in event: {event.offer_id}")
    if event.asset_id and event.asset_id not in {
        a.asset_id
        for a in dataset.assets
        if (is_visible(a, as_of) if as_of else a.reuse_rights is not ReuseRights.NOT_PERMITTED)
    }:
        # An asset that may not be reused is reported exactly like one that does not exist.
        raise ValueError(f"unknown asset_id in event: {event.asset_id}")


def _apply(dataset: TsteDataset, event: ReplanEvent, as_of: date | None) -> TsteDataset:
    _require(dataset, event, as_of)
    if event.event_type is EventType.MEMBER_UNAVAILABLE:
        return dataset.model_copy(
            update={
                "capacity": tuple(
                    c.model_copy(update={"available_hours_per_week": 0.0})
                    if c.person_id == event.person_id
                    else c
                    for c in dataset.capacity
                ),
                "support_offers": tuple(
                    o.model_copy(update={"revoked": True})
                    if o.expert_person_id == event.person_id
                    else o
                    for o in dataset.support_offers
                ),
            }
        )
    if event.event_type is EventType.DEMAND_SURGE:
        roles = []
        for role in dataset.roles:
            if role.role_id != event.role_id:
                roles.append(role)
                continue
            skills = role.required_skills
            if event.extra_skill_id and event.extra_skill_id not in {s.skill_id for s in skills}:
                skills = (
                    *skills,
                    SkillRequirement(
                        skill_id=event.extra_skill_id,
                        min_evidence_level=event.extra_skill_min_level,
                        severity=Severity.HARD,
                    ),
                )
            roles.append(
                role.model_copy(
                    update={
                        "capacity_hours_per_week": min(
                            60.0, role.capacity_hours_per_week + event.extra_hours_per_week
                        ),
                        "required_review_touchpoints_per_week": min(
                            20,
                            role.required_review_touchpoints_per_week
                            + event.extra_review_touchpoints,
                        ),
                        "required_skills": skills,
                    }
                )
            )
        return dataset.model_copy(update={"roles": tuple(roles)})
    if event.event_type is EventType.LOCATION_CHANGE:
        return dataset.model_copy(
            update={
                "capacity": tuple(
                    c.model_copy(
                        update={
                            "work_context": c.work_context.model_copy(
                                update={"location": event.new_location}
                            )
                        }
                    )
                    if c.person_id == event.person_id
                    else c
                    for c in dataset.capacity
                )
            }
        )
    if event.event_type is EventType.STRETCH_WISH:
        # The person discloses a Stretch wish for scenario comparison (HC-T6).
        existing = [p for p in dataset.preferences if p.person_id == event.person_id]
        others = tuple(p for p in dataset.preferences if p.person_id != event.person_id)
        base = existing[0] if existing else None
        scope = tuple(
            dict.fromkeys((*(base.disclosure_scope if base else ()), Purpose.SCENARIO_COMPARISON))
        )
        merged = SharedPreference(
            preference_id=base.preference_id if base else f"pref-event-{event.person_id}",
            person_id=event.person_id or "",
            disclosure_scope=scope,
            career_goals=base.career_goals if base else (),
            stretch_skill_ids=tuple(
                dict.fromkeys((*(base.stretch_skill_ids if base else ()), *event.skill_ids))
            ),
            collaboration_needs=base.collaboration_needs if base else (),
            review_touchpoints_per_week=base.review_touchpoints_per_week if base else None,
            expires_at=base.expires_at if base else None,
            revoked=False,
        )
        return dataset.model_copy(update={"preferences": (*others, merged)})
    if event.event_type is EventType.REVIEWER_UNAVAILABLE:
        # Neither an on-team reviewer nor an outside Expert can review or approve any more.
        return dataset.model_copy(
            update={
                "persons": tuple(
                    p.model_copy(update={"can_serve_as_approver": False})
                    if p.person_id == event.person_id
                    else p
                    for p in dataset.persons
                )
            }
        )
    if event.event_type is EventType.SYNCHRONOUS_WINDOW:
        return dataset.model_copy(
            update={
                "capacity": tuple(
                    c.model_copy(
                        update={
                            "work_context": c.work_context.model_copy(
                                update={
                                    "core_hours_start": event.core_hours_start,
                                    "core_hours_end": event.core_hours_end,
                                }
                            )
                        }
                    )
                    if event.person_id in (None, c.person_id)
                    else c
                    for c in dataset.capacity
                )
            }
        )
    if event.event_type is EventType.SKILL_EVIDENCE_STALE:
        # Expired evidence reads as 'not verified', never as 'cannot do it'.
        return dataset.model_copy(
            update={
                "evidence": tuple(
                    e.model_copy(update={"valid_until": STALE_SINCE})
                    if e.person_id == event.person_id and e.skill_id in event.skill_ids
                    else e
                    for e in dataset.evidence
                )
            }
        )
    if event.event_type is EventType.ASSET_REUSE_PERMISSION_MISSING:
        # The permission can no longer be confirmed: treated as unknown, never as permitted.
        return dataset.model_copy(
            update={
                "assets": tuple(
                    a.model_copy(update={"reuse_rights": ReuseRights.UNKNOWN})
                    if a.asset_id == event.asset_id
                    else a
                    for a in dataset.assets
                )
            }
        )
    if event.event_type is EventType.MENTOR_PENDING:
        return dataset.model_copy(
            update={
                "support_requests": tuple(
                    r.model_copy(update={"acceptance_status": AcceptanceStatus.PENDING})
                    if r.offer_id == event.offer_id
                    and r.acceptance_status is AcceptanceStatus.ACCEPTED
                    else r
                    for r in dataset.support_requests
                )
            }
        )
    return dataset


def apply_events(
    dataset: TsteDataset, events: tuple[ReplanEvent, ...], as_of: date | None = None
) -> TsteDataset:
    for event in events:
        dataset = _apply(dataset, event, as_of)
    return dataset


class ConstraintChange(TsteModel):
    constraint_id: str
    role_id: str | None
    before: ConstraintStatus | None
    after: ConstraintStatus | None
    message: str


class ExpertOption(TsteModel):
    """A declared, currently usable Expert who could cover a gap. Acceptance is still required."""

    role_id: str
    skill_id: str | None
    offer_id: str
    expert_person_id: str
    support_type: SupportType


class ReplanImpact(TsteModel):
    events: tuple[ReplanEvent, ...]
    team_before: TeamEditResult | None
    team_after: TeamEditResult | None
    affected_role_ids: tuple[str, ...]
    reasons: tuple[str, ...]
    constraint_changes: tuple[ConstraintChange, ...]
    expert_options: tuple[ExpertOption, ...]
    additional_review_requirements: tuple[str, ...]
    uncovered_needs: tuple[str, ...]
    operating_improvement: OperatingImprovement | None


def _describe(
    event: ReplanEvent,
    names: dict[str, str],
    titles: dict[str, str],
    assets: dict[str, str] | None = None,
) -> str:
    who = names.get(event.person_id or "", event.person_id or "")
    role = titles.get(event.role_id or "", event.role_id or "")
    if event.event_type is EventType.MEMBER_UNAVAILABLE:
        return f"{who} が不在になった"
    if event.event_type is EventType.DEMAND_SURGE:
        parts = []
        if event.extra_hours_per_week:
            parts.append(f"稼働 +{event.extra_hours_per_week:g}h/週")
        if event.extra_skill_id:
            parts.append(f"追加スキル {event.extra_skill_id}（{event.extra_skill_min_level} 以上）")
        if event.extra_review_touchpoints:
            parts.append(f"レビュー接点 +{event.extra_review_touchpoints}回/週")
        return f"「{role}」の要求が増えた（{'、'.join(parts)}）"
    if event.event_type is EventType.LOCATION_CHANGE:
        return f"{who} の勤務地が {event.new_location} に変わった"
    if event.event_type is EventType.STRETCH_WISH:
        return f"{who} が Stretch 希望（{'、'.join(event.skill_ids)}）を公開した"
    if event.event_type is EventType.REVIEWER_UNAVAILABLE:
        return f"{who} がレビュー・承認を行えなくなった"
    if event.event_type is EventType.SYNCHRONOUS_WINDOW:
        target = who if event.person_id else "全員"
        return (
            f"{target} の同期できる時間帯が "
            f"{event.core_hours_start}:00〜{event.core_hours_end}:00 に変わった"
        )
    if event.event_type is EventType.SKILL_EVIDENCE_STALE:
        return (
            f"{who} の {'、'.join(event.skill_ids)} の根拠が期限切れになった"
            "（能力不足ではなく、再確認が必要）"
        )
    if event.event_type is EventType.MENTOR_PENDING:
        return f"支援（{event.offer_id}）の承諾が保留に戻った"
    if event.event_type is EventType.ASSET_REUSE_PERMISSION_MISSING:
        name = (assets or {}).get(event.asset_id or "", "資産")
        return f"{name} の再利用許可が確認できなくなった（確認できるまで使わない）"
    return "拠点間の連携で認識相違が起きている"


def compute_impact(
    before: TsteDataset,
    after: TsteDataset,
    current_team: TeamProposal | None,
    events: tuple[ReplanEvent, ...],
    as_of: date,
) -> ReplanImpact:
    names = {p.person_id: p.pseudonym for p in after.persons}
    titles = {r.role_id: r.title for r in after.roles}
    asset_names = {a.asset_id: a.name for a in after.assets}
    reasons = tuple(_describe(e, names, titles, asset_names) for e in events)
    if current_team is None:
        return ReplanImpact(
            events=events,
            team_before=None,
            team_after=None,
            affected_role_ids=(),
            reasons=reasons,
            constraint_changes=(),
            expert_options=(),
            additional_review_requirements=(),
            uncovered_needs=(),
            operating_improvement=None,
        )

    team_before = evaluate_team(before, current_team, as_of)
    team_after = evaluate_team(after, current_team, as_of)
    old = {r.constraint_id: r for r in team_before.evaluation.results}
    new = {r.constraint_id: r for r in team_after.evaluation.results}
    changes: list[ConstraintChange] = []
    for cid in sorted(set(old) | set(new)):
        was, now = old.get(cid), new.get(cid)
        if was is not None and now is not None and was.status is now.status:
            continue
        source = now or was
        assert source is not None
        changes.append(
            ConstraintChange(
                constraint_id=cid,
                role_id=source.role_id,
                before=was.status if was else None,
                after=now.status if now else None,
                message=source.message,
            )
        )

    assignee = {a.role_id: a.person_id for a in current_team.assignments}
    affected = {c.role_id for c in changes if c.role_id}
    for event in events:
        if event.event_type is EventType.MEMBER_UNAVAILABLE:
            affected |= {r for r, p in assignee.items() if p == event.person_id}
        if event.event_type is EventType.DEMAND_SURGE and event.role_id in assignee:
            affected.add(event.role_id or "")
    affected &= set(assignee)

    absent = {
        e.person_id
        for e in events
        if e.event_type is EventType.MEMBER_UNAVAILABLE and e.person_id is not None
    }
    options: list[ExpertOption] = []
    uncovered: list[str] = []
    review: list[str] = []
    coverage = {c.role_id: c for c in team_after.evaluation.coverage}
    review_offers = [
        o for o in qualified_review_offers(after, as_of) if o.expert_person_id not in absent
    ]
    for event in events:
        if event.event_type is EventType.SKILL_EVIDENCE_STALE:
            affected |= {r for r, p in assignee.items() if p == event.person_id}
    for role_id in sorted(affected):
        cov = coverage.get(role_id)
        if cov is None:
            continue
        person_gone = assignee[role_id] in absent
        for skill in cov.skills:
            open_gap = skill.status not in (
                SkillCoverageStatus.MET,
                SkillCoverageStatus.SUPPORTED_STRETCH,
            )
            if skill.severity is not Severity.HARD or not (open_gap or person_gone):
                continue
            found = [
                offer
                for offer in qualified_skill_offers(
                    after, as_of, skill.skill_id, skill.required_level
                )
                if offer.expert_person_id not in absent | {assignee[role_id]}
            ]
            options.extend(
                ExpertOption(
                    role_id=role_id,
                    skill_id=skill.skill_id,
                    offer_id=offer.offer_id,
                    expert_person_id=offer.expert_person_id,
                    support_type=offer.support_type,
                )
                for offer in found
            )
            if not found:
                uncovered.append(
                    f"{titles[role_id]}: {skill.skill_id}（{skill.required_level} 以上）を"
                    "支援できる Expert が登録されていない"
                )
    for task in after.tasks:
        reviewer_role = task.reviewer_role_id
        if reviewer_role is None or task.role_id not in assignee:
            continue
        reviewer_person = assignee.get(reviewer_role)
        result = next(
            (
                r
                for r in team_after.evaluation.results
                if r.constraint_id == f"reviewer:{task.task_id}"
            ),
            None,
        )
        reviewer_gone = reviewer_person in absent
        if not reviewer_gone and (result is None or result.status is ConstraintStatus.PASSED):
            continue
        review.append(
            f"{titles[task.role_id]}: 「{task.title}」の最終レビューを行う権限者の支援が必要"
        )
        options.extend(
            ExpertOption(
                role_id=task.role_id,
                skill_id=None,
                offer_id=offer.offer_id,
                expert_person_id=offer.expert_person_id,
                support_type=offer.support_type,
            )
            for offer in review_offers
            if offer.expert_person_id != assignee[task.role_id]
        )
        if not review_offers:
            uncovered.append(
                f"{titles[task.role_id]}: 「{task.title}」をレビューできる"
                "権限者 Expert が登録されていない"
            )
    for event in events:
        if event.event_type is EventType.DEMAND_SURGE and event.extra_review_touchpoints:
            title = titles.get(event.role_id or "", "")
            review.append(f"{title}: レビュー接点を週{event.extra_review_touchpoints}回追加")
    improvement = (
        improve_work_context(after, current_team, as_of)
        if any(
            e.event_type in (EventType.COORDINATION_ISSUE, EventType.SYNCHRONOUS_WINDOW)
            for e in events
        )
        else None
    )
    return ReplanImpact(
        events=events,
        team_before=team_before,
        team_after=team_after,
        affected_role_ids=tuple(sorted(affected)),
        reasons=reasons,
        constraint_changes=tuple(changes),
        expert_options=tuple(dict.fromkeys(options)),
        additional_review_requirements=tuple(dict.fromkeys(review)),
        uncovered_needs=tuple(dict.fromkeys(uncovered)),
        operating_improvement=improvement,
    )
