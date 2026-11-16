"""Deterministic hard-constraint evaluation (HC-T4). Pure functions; no scoring.

A violated hard constraint can never be offset by anything: feasibility is derived only
from constraint statuses. Unknown/expired/unverified evidence is "pending confirmation",
never "qualified" and never "unqualified".
"""

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from app.tste.domain.dataset import TsteDataset
from app.tste.domain.enums import (
    AcceptanceStatus,
    EvidenceLevel,
    Purpose,
    Severity,
    SupportType,
)
from app.tste.domain.evaluation import (
    ConstraintCounts,
    ConstraintResult,
    ConstraintStatus,
    Evaluation,
    Feasibility,
    RoleCoverage,
    SkillCoverage,
    SkillCoverageStatus,
)
from app.tste.domain.models import (
    CapabilityEvidence,
    RoleRequirement,
    SkillRequirement,
    SupportOffer,
    SupportRequest,
    TstePerson,
)
from app.tste.domain.proposal import Assignment, TeamProposal
from app.tste.domain.reason_codes import REASON_CATALOG, ReasonCode

PURPOSE = Purpose.SCENARIO_COMPARISON


@dataclass(frozen=True)
class _Skill:
    status: SkillCoverageStatus
    verified_level: EvidenceLevel | None
    refs: tuple[str, ...]
    message: str


@dataclass(frozen=True)
class _Support:
    status: ConstraintStatus
    reason: ReasonCode | None
    refs: tuple[str, ...]


def _at_least(level: EvidenceLevel, minimum: EvidenceLevel) -> bool:
    ordinal, needed = level.ordinal, minimum.ordinal
    return ordinal is not None and needed is not None and ordinal >= needed


class _Index:
    def __init__(self, dataset: TsteDataset, proposal: TeamProposal, as_of: date) -> None:
        self.as_of = as_of
        self.proposal = proposal
        self.roles = {r.role_id: r for r in dataset.roles}
        self.persons = {p.person_id: p for p in dataset.persons}
        self.offers = {o.offer_id: o for o in dataset.support_offers}
        self.dataset = dataset
        self.evidence: dict[tuple[str, str], list[CapabilityEvidence]] = defaultdict(list)
        for item in dataset.evidence:
            if PURPOSE in item.allowed_purposes:
                self.evidence[(item.person_id, item.skill_id)].append(item)
        self.requests: dict[str, list[SupportRequest]] = defaultdict(list)
        for request in dataset.support_requests:
            self.requests[request.role_id].append(request)
        for assignment in proposal.assignments:
            if assignment.role_id not in self.roles:
                raise ValueError(f"unknown role_id in proposal: {assignment.role_id}")
            if assignment.person_id not in self.persons:
                raise ValueError(f"unknown person_id in proposal: {assignment.person_id}")

    def hours(self, assignment: Assignment) -> float:
        return assignment.hours_per_week or self.roles[assignment.role_id].capacity_hours_per_week

    def best_verified_level(self, person_id: str, skill_id: str) -> EvidenceLevel | None:
        levels = [
            e.level
            for e in self.evidence[(person_id, skill_id)]
            if e.is_verified(self.as_of) and e.level.ordinal is not None
        ]
        return max(levels, key=lambda lv: lv.ordinal or 0, default=None)

    def stretch_consented(self, person_id: str, skill_id: str) -> bool:
        return any(
            p.person_id == person_id
            and skill_id in p.stretch_skill_ids
            and p.is_usable_for(PURPOSE, self.as_of)
            for p in self.dataset.preferences
        )


def _assess_skill(ix: _Index, person_id: str, req: SkillRequirement) -> _Skill:
    records = ix.evidence[(person_id, req.skill_id)]
    verified = ix.best_verified_level(person_id, req.skill_id)

    def counts(e: CapabilityEvidence) -> bool:
        return (
            e.level is not EvidenceLevel.UNKNOWN
            and not e.is_expired(ix.as_of)
            and (e.verified_by is not None or not req.must_verify)
        )

    met = [e for e in records if counts(e) and _at_least(e.level, req.min_evidence_level)]
    if met:
        return _Skill(SkillCoverageStatus.MET, verified, tuple(e.evidence_id for e in met), "充足")
    unconfirmed = [
        e
        for e in records
        if e.level is EvidenceLevel.UNKNOWN
        or (_at_least(e.level, req.min_evidence_level) and not counts(e))
    ]
    if unconfirmed or not records:
        refs = tuple(e.evidence_id for e in unconfirmed)
        reason = "Evidence が未登録" if not records else "Evidence が未確認または期限切れ"
        return _Skill(
            SkillCoverageStatus.UNCONFIRMED, verified, refs, f"{reason}（能力不足とは断定しない）"
        )
    refs = tuple(e.evidence_id for e in records)
    return _Skill(
        SkillCoverageStatus.BELOW_REQUIRED, verified, refs, "検証済み Evidence が要求水準未満"
    )


def _support(
    ix: _Index, role_id: str, qualifies: Callable[[SupportOffer, TstePerson], bool]
) -> _Support:
    accepted: list[str] = []
    pending: list[str] = []
    blocked: list[str] = []
    for request in ix.requests[role_id]:
        offer = ix.offers[request.offer_id]
        expert = ix.persons[offer.expert_person_id]
        if request.acceptance_status is AcceptanceStatus.DECLINED or not qualifies(offer, expert):
            continue
        if not offer.is_usable(ix.as_of):
            blocked.append(request.request_id)
        elif request.acceptance_status is AcceptanceStatus.ACCEPTED:
            accepted.append(request.request_id)
        else:
            pending.append(request.request_id)
    if accepted:
        return _Support(ConstraintStatus.PASSED, None, tuple(accepted))
    if pending:
        return _Support(
            ConstraintStatus.PENDING_CONFIRMATION,
            ReasonCode.SUPPORT_ACCEPTANCE_PENDING,
            tuple(pending),
        )
    if blocked:
        return _Support(ConstraintStatus.FAILED, ReasonCode.NETWORK_ACCESS_DENIED, tuple(blocked))
    return _Support(ConstraintStatus.FAILED, ReasonCode.MENTOR_UNAVAILABLE, ())


def _result(
    constraint_id: str,
    role_id: str | None,
    person_id: str | None,
    status: ConstraintStatus,
    message: str,
    reason: ReasonCode | None = None,
    refs: tuple[str, ...] = (),
    extra_remedies: tuple[str, ...] = (),
) -> ConstraintResult:
    remedies = extra_remedies
    if status is not ConstraintStatus.PASSED and reason is not None:
        remedies = extra_remedies + REASON_CATALOG[reason].safe_alternatives
    return ConstraintResult(
        constraint_id=constraint_id,
        role_id=role_id,
        person_id=person_id,
        status=status,
        message=message,
        reason_code=reason if status is not ConstraintStatus.PASSED else None,
        evidence_refs=refs,
        remedies=remedies,
    )


def _skill_result(
    ix: _Index, assignment: Assignment, role: RoleRequirement, req: SkillRequirement
) -> tuple[ConstraintResult, SkillCoverageStatus, _Skill]:
    skill = _assess_skill(ix, assignment.person_id, req)
    cid = f"skill:{role.role_id}:{req.skill_id}"
    who = (role.role_id, assignment.person_id)
    if skill.status is SkillCoverageStatus.MET:
        return (
            _result(cid, *who, ConstraintStatus.PASSED, skill.message, refs=skill.refs),
            (skill.status),
            skill,
        )

    eligible = (
        assignment.is_stretch
        and role.allows_stretch
        and ix.stretch_consented(assignment.person_id, req.skill_id)
    )
    if eligible:

        def can_support(offer: SupportOffer, expert: TstePerson) -> bool:
            level = ix.best_verified_level(expert.person_id, req.skill_id)
            return (
                req.skill_id in offer.skill_ids
                and offer.support_type in (SupportType.MENTOR, SupportType.REVIEW)
                and level is not None
                and _at_least(level, req.min_evidence_level)
            )

        support = _support(ix, role.role_id, can_support)
        message = {
            ConstraintStatus.PASSED: "Stretch（承諾済みの適格な支援者によるレビュー付き）",
            ConstraintStatus.PENDING_CONFIRMATION: "Stretch: 支援者の承諾待ち",
            ConstraintStatus.FAILED: "Stretch に必要な適格な支援者が確保できていない",
        }[support.status]
        coverage = (
            SkillCoverageStatus.SUPPORTED_STRETCH
            if support.status is ConstraintStatus.PASSED
            else skill.status
        )
        return (
            _result(cid, *who, support.status, message, support.reason, support.refs),
            coverage,
            skill,
        )

    if skill.status is SkillCoverageStatus.UNCONFIRMED:
        status = ConstraintStatus.PENDING_CONFIRMATION
        reason = ReasonCode.INSUFFICIENT_EVIDENCE
    else:
        status = ConstraintStatus.FAILED
        reason = ReasonCode.INSUFFICIENT_EVIDENCE
    return (
        _result(cid, *who, status, skill.message, reason, skill.refs),
        skill.status,
        skill,
    )


def _capacity_result(ix: _Index, assignment: Assignment, role: RoleRequirement) -> ConstraintResult:
    cid = f"capacity:{role.role_id}"
    who = (role.role_id, assignment.person_id)
    windows = [w for w in ix.dataset.capacity if w.person_id == assignment.person_id]
    if not windows:
        return _result(
            cid,
            *who,
            ConstraintStatus.PENDING_CONFIRMATION,
            "Capacity が未登録（空き状況を確認できない）",
            ReasonCode.INFEASIBLE_HARD_CONSTRAINT,
        )
    covering = [
        w
        for w in windows
        if w.period.start <= role.period.start and w.period.end >= role.period.end
    ]
    if not covering:
        return _result(
            cid,
            *who,
            ConstraintStatus.FAILED,
            "Role の期間全体をカバーする Capacity がない",
            ReasonCode.INFEASIBLE_HARD_CONSTRAINT,
        )
    available = max(w.available_hours_per_week for w in covering)
    concurrent = sum(
        ix.hours(other)
        for other in ix.proposal.assignments
        if other.person_id == assignment.person_id
        and ix.roles[other.role_id].period.overlaps(role.period)
    )
    if concurrent > available:
        return _result(
            cid,
            *who,
            ConstraintStatus.FAILED,
            f"兼務を含む必要稼働 {concurrent:g}h/週が空き {available:g}h/週を超過",
            ReasonCode.INFEASIBLE_HARD_CONSTRAINT,
        )
    return _result(
        cid,
        *who,
        ConstraintStatus.PASSED,
        f"稼働 {concurrent:g}h/週 ≤ 空き {available:g}h/週",
    )


def _rule_results(
    ix: _Index, assignment: Assignment, role: RoleRequirement
) -> list[ConstraintResult]:
    confirmed = {(c.role_id, c.rule_index, c.person_id) for c in ix.proposal.confirmations}
    results = []
    for index, rule in enumerate(role.hard_rules):
        if rule.severity is not Severity.HARD:
            continue
        cid = f"rule:{role.role_id}:{index}"
        who = (role.role_id, assignment.person_id)
        if (role.role_id, index, assignment.person_id) in confirmed:
            results.append(
                _result(cid, *who, ConstraintStatus.PASSED, f"確認済み: {rule.description}")
            )
        elif rule.requires_approval:
            results.append(
                _result(
                    cid,
                    *who,
                    ConstraintStatus.REQUIRES_APPROVAL,
                    f"承認待ち: {rule.description}",
                    ReasonCode.INFEASIBLE_HARD_CONSTRAINT,
                    extra_remedies=("権限者に承認を依頼する",),
                )
            )
        else:
            results.append(
                _result(
                    cid,
                    *who,
                    ConstraintStatus.PENDING_CONFIRMATION,
                    f"確認待ち: {rule.description}",
                    ReasonCode.INFEASIBLE_HARD_CONSTRAINT,
                    extra_remedies=("条件を満たすことを担当者・管理者が確認する",),
                )
            )
    return results


def _reviewer_results(
    ix: _Index, assignment: Assignment, role: RoleRequirement
) -> list[ConstraintResult]:
    results = []
    for task in (t for t in ix.dataset.tasks if t.role_id == role.role_id and t.reviewer_role_id):
        reviewer_role_id = task.reviewer_role_id or ""
        cid = f"reviewer:{task.task_id}"
        who = (role.role_id, assignment.person_id)
        reviewer = ix.proposal.assignee_of(reviewer_role_id)
        if reviewer is not None and ix.persons[reviewer.person_id].can_serve_as_approver:
            results.append(
                _result(
                    cid, *who, ConstraintStatus.PASSED, "権限を持つレビュー担当者が配置されている"
                )
            )
            continue

        def can_review(offer: SupportOffer, expert: TstePerson) -> bool:
            return expert.can_serve_as_approver and offer.support_type in (
                SupportType.REVIEW,
                SupportType.MENTOR,
            )

        support = _support(ix, reviewer_role_id, can_review)
        if support.status is ConstraintStatus.PASSED:
            results.append(
                _result(
                    cid, *who, support.status, "承諾済みの権限者がレビューする", refs=support.refs
                )
            )
        else:
            message = (
                "レビュー担当の承諾待ち"
                if support.status is ConstraintStatus.PENDING_CONFIRMATION
                else f"タスク「{task.title}」の最終レビューを行う権限者がいない"
            )
            results.append(
                _result(cid, *who, support.status, message, support.reason, support.refs)
            )
    return results


def _feasibility(counts: ConstraintCounts) -> Feasibility:
    if counts.failed:
        return Feasibility.INFEASIBLE
    if counts.requires_approval:
        return Feasibility.AWAITING_APPROVAL
    if counts.pending_confirmation:
        return Feasibility.FEASIBLE_WITH_CONFIRMATIONS
    return Feasibility.FEASIBLE


def evaluate(dataset: TsteDataset, proposal: TeamProposal, as_of: date) -> Evaluation:
    ix = _Index(dataset, proposal, as_of)
    results: list[ConstraintResult] = []
    coverage: list[RoleCoverage] = []
    unfilled: list[str] = []

    for role in dataset.roles:
        assignment = proposal.assignee_of(role.role_id)
        if assignment is None:
            if role.is_critical:
                unfilled.append(role.role_id)
                results.append(
                    _result(
                        f"fill:{role.role_id}",
                        role.role_id,
                        None,
                        ConstraintStatus.FAILED,
                        f"必須 Role「{role.title}」に担当者がいない",
                        ReasonCode.INFEASIBLE_HARD_CONSTRAINT,
                    )
                )
            coverage.append(
                RoleCoverage(
                    role_id=role.role_id,
                    assignee_id=None,
                    skills=tuple(
                        SkillCoverage(
                            skill_id=s.skill_id,
                            required_level=s.min_evidence_level,
                            severity=s.severity,
                            status=SkillCoverageStatus.NOT_ASSIGNED,
                        )
                        for s in role.required_skills
                    ),
                )
            )
            continue

        person = ix.persons[assignment.person_id]
        if PURPOSE not in person.approved_scope:
            results.append(
                _result(
                    f"scope:{role.role_id}",
                    role.role_id,
                    person.person_id,
                    ConstraintStatus.FAILED,
                    "この目的での本人情報の利用が許可されていない",
                    ReasonCode.INFEASIBLE_HARD_CONSTRAINT,
                )
            )
        skills: list[SkillCoverage] = []
        for req in role.required_skills:
            result, covered, skill = _skill_result(ix, assignment, role, req)
            if req.severity is Severity.HARD:
                results.append(result)
            skills.append(
                SkillCoverage(
                    skill_id=req.skill_id,
                    required_level=req.min_evidence_level,
                    severity=req.severity,
                    status=covered,
                    verified_level=skill.verified_level,
                )
            )
        results.append(_capacity_result(ix, assignment, role))
        results.extend(_rule_results(ix, assignment, role))
        results.extend(_reviewer_results(ix, assignment, role))
        coverage.append(
            RoleCoverage(role_id=role.role_id, assignee_id=person.person_id, skills=tuple(skills))
        )

    counts = ConstraintCounts(
        passed=sum(r.status is ConstraintStatus.PASSED for r in results),
        pending_confirmation=sum(
            r.status is ConstraintStatus.PENDING_CONFIRMATION for r in results
        ),
        requires_approval=sum(r.status is ConstraintStatus.REQUIRES_APPROVAL for r in results),
        failed=sum(r.status is ConstraintStatus.FAILED for r in results),
    )
    confirmed_hours: dict[str, float] = {}
    for assignment in proposal.assignments:
        confirmed_hours[assignment.role_id] = sum(
            request.hours_per_week
            for request in ix.requests[assignment.role_id]
            if request.acceptance_status is AcceptanceStatus.ACCEPTED
            and ix.offers[request.offer_id].is_usable(as_of)
        )
    return Evaluation(
        feasibility=_feasibility(counts),
        counts=counts,
        results=tuple(results),
        coverage=tuple(coverage),
        unfilled_critical_role_ids=tuple(unfilled),
        confirmed_support_hours_by_role=confirmed_hours,
    )


@dataclass(frozen=True)
class CandidateFit:
    """Necessary-condition check for one (role, person) pair, used only to prune the search.

    The full ``evaluate`` still decides feasibility of every complete team.
    """

    scope_ok: bool
    capacity_ok: bool
    available_hours: float
    # (skill_id, status, consent_to_stretch) for hard skills only
    skills: tuple[tuple[str, SkillCoverageStatus, bool], ...]

    @property
    def pending_skill_count(self) -> int:
        return sum(status is not SkillCoverageStatus.MET for _, status, _ in self.skills)

    @property
    def plain_viable(self) -> bool:
        return (
            self.scope_ok
            and self.capacity_ok
            and all(s is not SkillCoverageStatus.BELOW_REQUIRED for _, s, _ in self.skills)
        )

    @property
    def stretch_skill_ids(self) -> tuple[str, ...]:
        """Hard skills that would need supported-stretch handling."""
        return tuple(sid for sid, s, _ in self.skills if s is not SkillCoverageStatus.MET)

    @property
    def stretch_consent_ok(self) -> bool:
        """Every skill that is not already met has a disclosed Stretch wish."""
        pending = [consent for _, s, consent in self.skills if s is not SkillCoverageStatus.MET]
        return bool(pending) and all(pending)


def assess_candidate(
    dataset: TsteDataset, role_id: str, person_id: str, as_of: date
) -> CandidateFit:
    ix = _Index(dataset, TeamProposal(), as_of)
    role = ix.roles[role_id]
    person = ix.persons[person_id]
    solo = TeamProposal(assignments=(Assignment(role_id=role_id, person_id=person_id),))
    ix_solo = _Index(dataset, solo, as_of)
    capacity = _capacity_result(ix_solo, solo.assignments[0], role)
    covering = [
        w.available_hours_per_week
        for w in dataset.capacity
        if w.person_id == person_id
        and w.period.start <= role.period.start
        and w.period.end >= role.period.end
    ]
    return CandidateFit(
        scope_ok=PURPOSE in person.approved_scope,
        capacity_ok=capacity.status is not ConstraintStatus.FAILED,
        available_hours=max(covering, default=0.0),
        skills=tuple(
            (
                req.skill_id,
                _assess_skill(ix, person_id, req).status,
                ix.stretch_consented(person_id, req.skill_id),
            )
            for req in role.required_skills
            if req.severity is Severity.HARD
        ),
    )


def qualified_skill_offers(
    dataset: TsteDataset, as_of: date, skill_id: str, min_level: EvidenceLevel
) -> list[SupportOffer]:
    """Usable offers whose expert holds current verified evidence at the required level."""
    ix = _Index(dataset, TeamProposal(), as_of)
    found = []
    for offer in sorted(dataset.support_offers, key=lambda o: o.offer_id):
        level = ix.best_verified_level(offer.expert_person_id, skill_id)
        if (
            offer.is_usable(as_of)
            and skill_id in offer.skill_ids
            and offer.support_type in (SupportType.MENTOR, SupportType.REVIEW)
            and level is not None
            and _at_least(level, min_level)
        ):
            found.append(offer)
    return found


def qualified_review_offers(dataset: TsteDataset, as_of: date) -> list[SupportOffer]:
    persons = {p.person_id: p for p in dataset.persons}
    return [
        offer
        for offer in sorted(dataset.support_offers, key=lambda o: o.offer_id)
        if offer.is_usable(as_of)
        and persons[offer.expert_person_id].can_serve_as_approver
        and offer.support_type in (SupportType.MENTOR, SupportType.REVIEW)
    ]
