"""Turn a bare team into an evaluated candidate, drafting support requests where needed.

Drafted requests are always PENDING: an Expert's support counts only after acceptance (HC-T6).
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from app.tste.domain.constraints import evaluate, qualified_review_offers, qualified_skill_offers
from app.tste.domain.dataset import TsteDataset
from app.tste.domain.enums import AcceptanceStatus
from app.tste.domain.evaluation import ConstraintStatus, Evaluation
from app.tste.domain.models import SupportOffer, SupportRequest
from app.tste.domain.proposal import TeamProposal
from app.tste.domain.reason_codes import ReasonCode

# Provisional sizing until the real support-hour rule is decided (OQ-06).
MIN_DRAFT_HOURS = 1.0


@dataclass(frozen=True)
class Assembled:
    proposal: TeamProposal
    support_plan: tuple[SupportRequest, ...]
    evaluation: Evaluation
    dataset: TsteDataset


def assemble(dataset: TsteDataset, proposal: TeamProposal, as_of: date) -> Assembled:
    first = evaluate(dataset, proposal, as_of)
    roles = {r.role_id: r for r in dataset.roles}
    tasks = {t.task_id: t for t in dataset.tasks}
    used: defaultdict[str, float] = defaultdict(float)
    for request in dataset.support_requests:
        if request.acceptance_status is not AcceptanceStatus.DECLINED:
            used[request.offer_id] += request.hours_per_week
    drafts: list[SupportRequest] = []

    def exists(role_id: str, offer_id: str) -> bool:
        return any(
            r.role_id == role_id and r.offer_id == offer_id
            for r in (*dataset.support_requests, *drafts)
        )

    def draft(role_id: str, offers: list[SupportOffer], excluded_person: str) -> None:
        for offer in offers:
            if offer.expert_person_id == excluded_person:
                continue
            if exists(role_id, offer.offer_id):
                return
            hours = min(
                offer.max_hours_per_week - used[offer.offer_id],
                max(MIN_DRAFT_HOURS, float(roles[role_id].required_review_touchpoints_per_week)),
            )
            if hours < MIN_DRAFT_HOURS:
                continue
            used[offer.offer_id] += hours
            drafts.append(
                SupportRequest(
                    request_id=f"draft-{role_id}-{offer.offer_id}",
                    is_draft=True,
                    offer_id=offer.offer_id,
                    role_id=role_id,
                    hours_per_week=hours,
                    acceptance_status=AcceptanceStatus.PENDING,
                )
            )
            return

    for result in first.results:
        if result.status is not ConstraintStatus.FAILED:
            continue
        if result.reason_code is not ReasonCode.MENTOR_UNAVAILABLE or result.person_id is None:
            continue
        kind, _, rest = result.constraint_id.partition(":")
        if kind == "skill":
            role_id, _, skill_id = rest.partition(":")
            level = next(
                s.min_evidence_level
                for s in roles[role_id].required_skills
                if s.skill_id == skill_id
            )
            draft(
                role_id, qualified_skill_offers(dataset, as_of, skill_id, level), result.person_id
            )
        elif kind == "reviewer":
            reviewer_role = tasks[rest].reviewer_role_id
            if reviewer_role is not None:
                draft(reviewer_role, qualified_review_offers(dataset, as_of), result.person_id)

    assigned_roles = {a.role_id for a in proposal.assignments}
    existing = tuple(
        r
        for r in dataset.support_requests
        if r.role_id in assigned_roles and r.acceptance_status is not AcceptanceStatus.DECLINED
    )
    if not drafts:
        return Assembled(proposal, existing, first, dataset)
    enriched = dataset.model_copy(update={"support_requests": (*dataset.support_requests, *drafts)})
    return Assembled(proposal, (*existing, *drafts), evaluate(enriched, proposal, as_of), enriched)
