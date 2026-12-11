# HC-R1: relationship_strength is private to the focal user.
# Never expose raw scores in API responses.
# HC-R2: do not derive or surface predictions of individual negative outcomes from graph data.
# HC-R3: recommendation data must not flow to HR evaluation or performance management pipelines.
# HC-R4: individual graph data must not be aggregated for organizational surveillance.
# AI Design Principle: AI presents options; humans decide. All recommendations are suggestions only.
import hashlib
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import UUID

from app.domain.discover_engine import DiscoverEngine, PersonContextSet
from app.domain.entities import (
    CommunityMembership,
    OrganizationUnit,
    Person,
    PersonActivity,
    PersonSkill,
    ProjectParticipation,
    Skill,
)
from app.domain.enums import RecommendationFeedbackType, RecommendationType, Visibility
from app.domain.recommendation import Recommendation, RecommendationReasonCode
from app.domain.recommendation_engine import RecommendationEngine
from app.domain.recommendation_feedback import RecommendationFeedbackEvent
from app.domain.relationships import RelationshipProfile

_PERSON_COOLDOWN: dict[RecommendationFeedbackType, int] = {
    RecommendationFeedbackType.DISMISSED: 28,
    RecommendationFeedbackType.SNOOZED: 60,
    RecommendationFeedbackType.NOT_RELEVANT: 90,
    RecommendationFeedbackType.CONTACTED: 28,
}
_REDUCE_SIMILAR_COOLDOWN = 180


def _week_key(person_id: UUID, year: int, week: int, rec: Recommendation) -> str:
    seed = f"{person_id}:{year}-W{week:02d}:{rec.person_id}"
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()


_INVESTMENT_NAMES_SHOWN = 3


def _investment_reason(skill_names: tuple[str, ...]) -> str:
    """Facts only: which skills are public, and that there is little contact on record."""
    shown = "・".join(skill_names[:_INVESTMENT_NAMES_SHOWN])
    more = "ほか" if len(skill_names) > _INVESTMENT_NAMES_SHOWN else ""
    return f"公開スキル（{shown}{more}）があります。交流の記録は、まだ少ない状態です。"


def _is_suppressed(
    feedback_events: tuple[RecommendationFeedbackEvent, ...],
    candidate_person_id: UUID,
    candidate_reason_code: str,
    now: datetime,
) -> bool:
    for event in feedback_events:
        if event.feedback_type == RecommendationFeedbackType.REDUCE_SIMILAR:
            if event.reason_code == candidate_reason_code and (now - event.occurred_at) < timedelta(
                days=_REDUCE_SIMILAR_COOLDOWN
            ):
                return True
        elif event.subject_person_id == candidate_person_id:
            days = _PERSON_COOLDOWN.get(event.feedback_type, 0)
            if days > 0 and (now - event.occurred_at) < timedelta(days=days):
                return True
    return False


class RecommendationFactReader(Protocol):
    def list_people(self) -> tuple[Person, ...]: ...

    def list_organization_units(self) -> tuple[OrganizationUnit, ...]: ...

    def list_project_participations(self) -> tuple[ProjectParticipation, ...]: ...

    def list_community_memberships(self) -> tuple[CommunityMembership, ...]: ...

    def list_person_activities(self) -> tuple[PersonActivity, ...]: ...

    def list_skills(self) -> tuple[Skill, ...]: ...

    def list_person_skills(self) -> tuple[PersonSkill, ...]: ...


class RecommendationProfileReader(Protocol):
    def list_all(self) -> tuple[RelationshipProfile, ...]: ...


class FeedbackReader(Protocol):
    def list_for_person(
        self, current_person_id: UUID
    ) -> tuple[RecommendationFeedbackEvent, ...]: ...


@dataclass(frozen=True, slots=True)
class RecommendedPerson:
    recommendation: Recommendation
    display_name: str
    role: str | None
    organization_id: UUID | None
    organization_name: str | None
    location: str | None
    avatar_url: str | None
    skill_names: tuple[str, ...] = ()


def _build_context(
    people_by_id: dict[UUID, Person],
    participations: tuple[ProjectParticipation, ...],
    memberships: tuple[CommunityMembership, ...],
    activities: tuple[PersonActivity, ...],
) -> dict[UUID, PersonContextSet]:
    project_ids: dict[UUID, set[UUID]] = defaultdict(set)
    for p in participations:
        project_ids[p.person_id].add(p.project_id)

    community_ids: dict[UUID, set[UUID]] = defaultdict(set)
    for m in memberships:
        if m.left_at is None:
            community_ids[m.person_id].add(m.community_id)

    activity_ids: dict[UUID, set[UUID]] = defaultdict(set)
    for a in activities:
        if a.visibility != Visibility.PRIVATE:
            activity_ids[a.person_id].add(a.activity_id)

    return {
        person_id: PersonContextSet(
            project_ids=frozenset(project_ids.get(person_id, ())),
            community_ids=frozenset(community_ids.get(person_id, ())),
            activity_ids=frozenset(activity_ids.get(person_id, ())),
            org_unit_id=person.primary_organization_unit_id,
        )
        for person_id, person in people_by_id.items()
    }


def _enrich(
    recommendations: tuple[Recommendation, ...],
    people_by_id: dict[UUID, Person],
    org_by_id: dict[UUID, OrganizationUnit],
    skill_names_by_person_id: dict[UUID, tuple[str, ...]],
) -> list[RecommendedPerson]:
    result: list[RecommendedPerson] = []
    for rec in recommendations:
        person = people_by_id.get(rec.person_id)
        if person is None:
            continue
        org = (
            org_by_id.get(person.primary_organization_unit_id)
            if person.primary_organization_unit_id is not None
            else None
        )
        result.append(
            RecommendedPerson(
                recommendation=rec,
                display_name=person.display_name,
                role=person.role,
                organization_id=person.primary_organization_unit_id,
                organization_name=org.name if org is not None else None,
                location=person.location,
                avatar_url=person.avatar_url,
                skill_names=skill_names_by_person_id.get(person.id, ()),
            )
        )
    return result


class PersonalRecommendationQueryService:
    def __init__(
        self,
        fact_reader: RecommendationFactReader,
        profile_reader: RecommendationProfileReader,
        *,
        feedback_reader: FeedbackReader | None = None,
        engine: RecommendationEngine | None = None,
        discover_engine: DiscoverEngine | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._fact_reader = fact_reader
        self._profile_reader = profile_reader
        self._feedback_reader = feedback_reader
        self._engine = engine or RecommendationEngine()
        self._discover_engine = discover_engine or DiscoverEngine()
        self._clock = clock or (lambda: datetime.now(UTC))

    def get_for_current_user(
        self,
        current_person_id: UUID,
        *,
        limit: int = 3,
    ) -> tuple[RecommendedPerson, ...]:
        profiles = self._profile_reader.list_all()
        people_by_id = {person.id: person for person in self._fact_reader.list_people()}
        org_by_id = {org.id: org for org in self._fact_reader.list_organization_units()}

        skill_by_id = {s.id: s.name for s in self._fact_reader.list_skills()}
        skill_names_by_person_id: dict[UUID, tuple[str, ...]] = {}
        for ps in self._fact_reader.list_person_skills():
            if not ps.is_public:
                continue
            name = skill_by_id.get(ps.skill_id)
            if name is not None:
                skill_names_by_person_id.setdefault(ps.person_id, ())
                skill_names_by_person_id[ps.person_id] = (
                    *skill_names_by_person_id[ps.person_id],
                    name,
                )

        # RECONNECT
        reconnect_recs = self._engine.recommend(current_person_id, profiles, limit=limit)
        reconnect_results = _enrich(
            reconnect_recs, people_by_id, org_by_id, skill_names_by_person_id
        )

        # DISCOVER
        participations = self._fact_reader.list_project_participations()
        memberships = self._fact_reader.list_community_memberships()
        activities = self._fact_reader.list_person_activities()
        context_by_person = _build_context(people_by_id, participations, memberships, activities)

        discover_recs = self._discover_engine.discover(
            current_person_id,
            list(people_by_id.keys()),
            profiles,
            context_by_person,
            limit=limit,
        )
        discover_results = _enrich(discover_recs, people_by_id, org_by_id, skill_names_by_person_id)

        # Grouped by kind, never ordered across kinds (ADR-020 R-4): no hidden comparison of one
        # kind of suggestion against another. Within a kind, the engines' own order stands.
        all_results: tuple[RecommendedPerson, ...] = (*reconnect_results, *discover_results)

        if self._feedback_reader is None:
            return all_results

        now = self._clock()
        feedback_events = self._feedback_reader.list_for_person(current_person_id)
        return tuple(
            rp
            for rp in all_results
            if not _is_suppressed(
                feedback_events,
                rp.recommendation.person_id,
                rp.recommendation.reason_code,
                now,
            )
        )

    def get_investment_for_current_user(
        self,
        current_person_id: UUID,
        *,
        limit: int = 3,
        skill_name: str | None = None,
    ) -> tuple[RecommendedPerson, ...]:
        profiles = self._profile_reader.list_all()
        people_by_id = {person.id: person for person in self._fact_reader.list_people()}
        org_by_id = {org.id: org for org in self._fact_reader.list_organization_units()}

        skill_by_id = {s.id: s.name for s in self._fact_reader.list_skills()}
        skill_names_by_person_id: dict[UUID, tuple[str, ...]] = {}
        for ps in self._fact_reader.list_person_skills():
            if not ps.is_public:
                continue
            name = skill_by_id.get(ps.skill_id)
            if name is not None:
                skill_names_by_person_id.setdefault(ps.person_id, ())
                skill_names_by_person_id[ps.person_id] = (
                    *skill_names_by_person_id[ps.person_id],
                    name,
                )

        candidates: list[RecommendedPerson] = []
        for profile in profiles:
            if current_person_id not in (profile.pair.person_a_id, profile.pair.person_b_id):
                continue
            if profile.relationship_strength >= 0.4:
                continue
            other_id = (
                profile.pair.person_b_id
                if profile.pair.person_a_id == current_person_id
                else profile.pair.person_a_id
            )
            skill_names = skill_names_by_person_id.get(other_id, ())
            if not skill_names:
                continue
            person = people_by_id.get(other_id)
            if person is None:
                continue
            org = (
                org_by_id.get(person.primary_organization_unit_id)
                if person.primary_organization_unit_id
                else None
            )
            if skill_name is not None and skill_name not in skill_names:
                continue
            reason_text = _investment_reason(skill_names)
            rec = Recommendation(
                person_id=other_id,
                category=RecommendationType.INVESTMENT,
                reason_code=RecommendationReasonCode.INVESTMENT_POTENTIAL,
                reason_text=reason_text,
                last_contact_at=profile.last_meaningful_interaction_at,
                relationship_state=profile.state,
                historical_depth=profile.relationship_strength,
            )
            candidates.append(
                RecommendedPerson(
                    recommendation=rec,
                    display_name=person.display_name,
                    role=person.role,
                    organization_id=org.id if org else None,
                    organization_name=org.name if org else None,
                    location=person.location,
                    avatar_url=person.avatar_url,
                    skill_names=skill_names,
                )
            )

        # No rank (ADR-020 R-1): not by how many skills a person made public, nor by title or
        # relationship strength. A fixed shuffle that changes each ISO week, so the same people are
        # not always first and the order says nothing about anyone.
        week = self._clock().isocalendar()
        candidates.sort(
            key=lambda rp: _week_key(current_person_id, week.year, week.week, rp.recommendation)
        )
        if self._feedback_reader is not None:
            now = self._clock()
            feedback_events = self._feedback_reader.list_for_person(current_person_id)
            candidates = [
                rp
                for rp in candidates
                if not _is_suppressed(
                    feedback_events,
                    rp.recommendation.person_id,
                    rp.recommendation.reason_code,
                    now,
                )
            ]
        return tuple(candidates[:limit])
