from collections import defaultdict
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from app.domain.entities import (
    Activity,
    Community,
    CommunityMembership,
    OrganizationUnit,
    Person,
    PersonActivity,
    PersonSkill,
    ProjectContext,
    ProjectParticipation,
    Skill,
)
from app.domain.enums import RecommendationFeedbackType, RecommendationType, Visibility
from app.domain.facts import CanonicalFactSet
from app.domain.interactions import InteractionEvent
from app.domain.recommendation import RecommendationReasonCode
from app.domain.recommendation_feedback import RecommendationFeedbackEvent
from app.domain.relationships import RelationshipContext, RelationshipProfile
from app.domain.value_objects import Confidence, ExternalIdentifier, PersonPair, normalize_utc
from app.infrastructure.persistence.models import (
    ActivityRecord,
    CollaborationOutcomeEventRecord,
    CommunityMembershipRecord,
    CommunityRecord,
    InteractionEventRecord,
    InteractionParticipantRecord,
    OrganizationUnitRecord,
    PersonActivityRecord,
    PersonExternalIdentifierRecord,
    PersonRecord,
    PersonSkillRecord,
    ProfileViewConsentRecord,
    ProfileViewRecord,
    ProjectContextRecord,
    ProjectParticipationRecord,
    RecommendationFeedbackRecord,
    RelationshipProfileRecord,
    SkillRecord,
    UserRelationshipFeedbackRecord,
)


def _database_utc(value: datetime, *, field_name: str) -> datetime:
    aware = value.replace(tzinfo=UTC) if value.utcoffset() is None else value
    return normalize_utc(aware, field_name=field_name)


SOURCE_RECORD_TYPES = (
    OrganizationUnitRecord,
    PersonRecord,
    PersonExternalIdentifierRecord,
    CommunityRecord,
    CommunityMembershipRecord,
    ActivityRecord,
    PersonActivityRecord,
    SkillRecord,
    PersonSkillRecord,
    ProjectContextRecord,
    ProjectParticipationRecord,
    InteractionEventRecord,
    InteractionParticipantRecord,
    UserRelationshipFeedbackRecord,
)


class SqlAlchemyFactRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def clear_all(self) -> None:
        for record_type in (
            RecommendationFeedbackRecord,
            UserRelationshipFeedbackRecord,
            InteractionParticipantRecord,
            InteractionEventRecord,
            ProjectParticipationRecord,
            PersonSkillRecord,
            PersonActivityRecord,
            CommunityMembershipRecord,
            ProjectContextRecord,
            SkillRecord,
            ActivityRecord,
            CommunityRecord,
            PersonExternalIdentifierRecord,
            PersonRecord,
            OrganizationUnitRecord,
        ):
            self._session.execute(delete(record_type))

    def replace_all(self, facts: CanonicalFactSet) -> None:
        self.clear_all()
        self._session.add_all(
            OrganizationUnitRecord(id=item.id, name=item.name) for item in facts.organization_units
        )
        self._session.flush()
        self._session.add_all(
            PersonRecord(
                id=item.id,
                display_name=item.display_name,
                joined_at=item.joined_at,
                hire_type=item.hire_type,
                primary_organization_unit_id=item.primary_organization_unit_id,
                role=item.role,
                career_level=item.career_level,
                location=item.location,
                avatar_url=item.avatar_url,
            )
            for item in facts.people
        )
        self._session.flush()
        self._session.add_all(
            PersonExternalIdentifierRecord(
                person_id=person.id,
                source_system=identifier.source_system,
                external_id=identifier.external_id,
            )
            for person in facts.people
            for identifier in person.external_identifiers
        )
        self._session.flush()
        self._session.add_all(
            CommunityRecord(id=item.id, name=item.name) for item in facts.communities
        )
        self._session.flush()
        self._session.add_all(
            CommunityMembershipRecord(
                person_id=item.person_id,
                community_id=item.community_id,
                joined_at=item.joined_at,
                left_at=item.left_at,
            )
            for item in facts.community_memberships
        )
        self._session.flush()
        self._session.add_all(
            ActivityRecord(id=item.id, name=item.name) for item in facts.activities
        )
        self._session.flush()
        self._session.add_all(
            PersonActivityRecord(
                person_id=item.person_id,
                activity_id=item.activity_id,
                declared_at=item.declared_at,
                visibility=item.visibility,
            )
            for item in facts.person_activities
        )
        self._session.flush()
        self._session.add_all(SkillRecord(id=item.id, name=item.name) for item in facts.skills)
        self._session.flush()
        self._session.add_all(
            PersonSkillRecord(
                person_id=item.person_id,
                skill_id=item.skill_id,
                declared_at=item.declared_at,
                is_public=item.is_public,
            )
            for item in facts.person_skills
        )
        self._session.flush()
        self._session.add_all(
            ProjectContextRecord(
                id=item.id,
                name=item.name,
                started_at=item.started_at,
                ended_at=item.ended_at,
            )
            for item in facts.projects
        )
        self._session.flush()
        self._session.add_all(
            ProjectParticipationRecord(
                person_id=item.person_id,
                project_id=item.project_id,
                started_at=item.started_at,
                ended_at=item.ended_at,
            )
            for item in facts.project_participations
        )
        self._session.flush()
        self._session.add_all(
            InteractionEventRecord(
                id=item.id,
                occurred_at=item.occurred_at,
                channel=item.channel,
                type=item.type,
                source=item.source,
                confidence=item.confidence.value,
                created_at=item.created_at,
                conversation_participant_count=item.conversation_participant_count,
                duration_bucket=item.duration_bucket,
                activity_id=item.activity_id,
                community_id=item.community_id,
                project_id=item.project_id,
                initiator_person_id=item.initiator_person_id,
                created_by_person_id=item.created_by_person_id,
                source_system=item.source_system,
                external_event_id=item.external_event_id,
            )
            for item in facts.interaction_events
        )
        self._session.flush()
        self._session.add_all(
            InteractionParticipantRecord(
                interaction_event_id=event.id,
                person_id=person_id,
            )
            for event in facts.interaction_events
            for person_id in event.participant_ids
        )
        self._session.flush()
        self._session.add_all(
            UserRelationshipFeedbackRecord(
                id=item.id,
                person_a_id=item.pair.person_a_id,
                person_b_id=item.pair.person_b_id,
                created_by_person_id=item.created_by_person_id,
                created_at=item.created_at,
            )
            for item in facts.user_relationship_feedback
        )
        self._session.flush()

    def list_people(self) -> tuple[Person, ...]:
        identifier_rows = self._session.execute(
            select(PersonExternalIdentifierRecord).order_by(
                PersonExternalIdentifierRecord.person_id,
                PersonExternalIdentifierRecord.source_system,
                PersonExternalIdentifierRecord.external_id,
            )
        ).scalars()
        identifiers_by_person: dict[UUID, list[ExternalIdentifier]] = defaultdict(list)
        for row in identifier_rows:
            identifiers_by_person[row.person_id].append(
                ExternalIdentifier(row.source_system, row.external_id)
            )

        person_rows = self._session.execute(
            select(PersonRecord).order_by(PersonRecord.id)
        ).scalars()
        return tuple(
            Person(
                id=row.id,
                display_name=row.display_name,
                joined_at=_database_utc(row.joined_at, field_name="joined_at"),
                hire_type=row.hire_type,
                primary_organization_unit_id=row.primary_organization_unit_id,
                external_identifiers=tuple(identifiers_by_person[row.id]),
                role=row.role,
                career_level=row.career_level,
                location=row.location,
                avatar_url=row.avatar_url,
            )
            for row in person_rows
        )

    def get_person(self, person_id: UUID) -> Person | None:
        row = self._session.get(PersonRecord, person_id)
        if row is None:
            return None
        identifier_rows = self._session.execute(
            select(PersonExternalIdentifierRecord)
            .where(PersonExternalIdentifierRecord.person_id == person_id)
            .order_by(
                PersonExternalIdentifierRecord.source_system,
                PersonExternalIdentifierRecord.external_id,
            )
        ).scalars()
        return Person(
            id=row.id,
            display_name=row.display_name,
            joined_at=_database_utc(row.joined_at, field_name="joined_at"),
            hire_type=row.hire_type,
            primary_organization_unit_id=row.primary_organization_unit_id,
            external_identifiers=tuple(
                ExternalIdentifier(item.source_system, item.external_id) for item in identifier_rows
            ),
            role=row.role,
            career_level=row.career_level,
            location=row.location,
            avatar_url=row.avatar_url,
        )

    def list_organization_units(self) -> tuple[OrganizationUnit, ...]:
        rows = self._session.execute(
            select(OrganizationUnitRecord).order_by(OrganizationUnitRecord.id)
        ).scalars()
        return tuple(OrganizationUnit(id=row.id, name=row.name) for row in rows)

    def list_communities(self) -> tuple[Community, ...]:
        rows = self._session.execute(select(CommunityRecord).order_by(CommunityRecord.id)).scalars()
        return tuple(Community(id=row.id, name=row.name) for row in rows)

    def list_community_memberships(self) -> tuple[CommunityMembership, ...]:
        rows = self._session.execute(
            select(CommunityMembershipRecord).order_by(
                CommunityMembershipRecord.person_id,
                CommunityMembershipRecord.community_id,
            )
        ).scalars()
        return tuple(
            CommunityMembership(
                person_id=row.person_id,
                community_id=row.community_id,
                joined_at=_database_utc(row.joined_at, field_name="joined_at"),
                left_at=(
                    _database_utc(row.left_at, field_name="left_at")
                    if row.left_at is not None
                    else None
                ),
            )
            for row in rows
        )

    def list_activities(self) -> tuple[Activity, ...]:
        rows = self._session.execute(select(ActivityRecord).order_by(ActivityRecord.id)).scalars()
        return tuple(Activity(id=row.id, name=row.name) for row in rows)

    def list_person_activities(self) -> tuple[PersonActivity, ...]:
        rows = self._session.execute(
            select(PersonActivityRecord).order_by(
                PersonActivityRecord.person_id,
                PersonActivityRecord.activity_id,
            )
        ).scalars()
        return tuple(
            PersonActivity(
                person_id=row.person_id,
                activity_id=row.activity_id,
                declared_at=_database_utc(row.declared_at, field_name="declared_at"),
                visibility=row.visibility,
            )
            for row in rows
        )

    def list_skills(self) -> tuple[Skill, ...]:
        rows = self._session.execute(select(SkillRecord).order_by(SkillRecord.id)).scalars()
        return tuple(Skill(id=row.id, name=row.name) for row in rows)

    def list_person_skills(self) -> tuple[PersonSkill, ...]:
        rows = self._session.execute(
            select(PersonSkillRecord).order_by(
                PersonSkillRecord.person_id,
                PersonSkillRecord.skill_id,
            )
        ).scalars()
        return tuple(
            PersonSkill(
                person_id=row.person_id,
                skill_id=row.skill_id,
                declared_at=_database_utc(row.declared_at, field_name="declared_at"),
                is_public=bool(row.is_public),
            )
            for row in rows
        )

    def list_person_skills_for(self, person_id: UUID) -> tuple[PersonSkill, ...]:
        rows = self._session.execute(
            select(PersonSkillRecord)
            .where(PersonSkillRecord.person_id == person_id)
            .order_by(PersonSkillRecord.skill_id)
        ).scalars()
        return tuple(
            PersonSkill(
                person_id=row.person_id,
                skill_id=row.skill_id,
                declared_at=_database_utc(row.declared_at, field_name="declared_at"),
                is_public=bool(row.is_public),
            )
            for row in rows
        )

    def toggle_person_skill_visibility(
        self, person_id: UUID, skill_id: UUID, *, is_public: bool
    ) -> None:
        self._session.execute(
            update(PersonSkillRecord)
            .where(
                PersonSkillRecord.person_id == person_id,
                PersonSkillRecord.skill_id == skill_id,
            )
            .values(is_public=is_public)
        )
        self._session.flush()

    def list_people_with_public_skill(self, skill_id: UUID) -> tuple[UUID, ...]:
        rows = self._session.execute(
            select(PersonSkillRecord.person_id).where(
                PersonSkillRecord.skill_id == skill_id,
                PersonSkillRecord.is_public == True,  # noqa: E712
            )
        ).scalars()
        return tuple(rows)

    def add_person_skill(self, person_id: UUID, skill_id: UUID, declared_at: datetime) -> None:
        existing = self._session.execute(
            select(PersonSkillRecord).where(
                PersonSkillRecord.person_id == person_id,
                PersonSkillRecord.skill_id == skill_id,
            )
        ).scalar_one_or_none()
        if existing is None:
            self._session.add(
                PersonSkillRecord(person_id=person_id, skill_id=skill_id, declared_at=declared_at)
            )
            self._session.flush()

    def remove_person_skill(self, person_id: UUID, skill_id: UUID) -> None:
        self._session.execute(
            delete(PersonSkillRecord).where(
                PersonSkillRecord.person_id == person_id,
                PersonSkillRecord.skill_id == skill_id,
            )
        )
        self._session.flush()

    def list_projects(self) -> tuple[ProjectContext, ...]:
        rows = self._session.execute(
            select(ProjectContextRecord).order_by(ProjectContextRecord.id)
        ).scalars()
        return tuple(
            ProjectContext(
                id=row.id,
                name=row.name,
                started_at=_database_utc(row.started_at, field_name="started_at"),
                ended_at=(
                    _database_utc(row.ended_at, field_name="ended_at")
                    if row.ended_at is not None
                    else None
                ),
            )
            for row in rows
        )

    def list_project_participations(self) -> tuple[ProjectParticipation, ...]:
        rows = self._session.execute(
            select(ProjectParticipationRecord).order_by(
                ProjectParticipationRecord.person_id,
                ProjectParticipationRecord.project_id,
            )
        ).scalars()
        return tuple(
            ProjectParticipation(
                person_id=row.person_id,
                project_id=row.project_id,
                started_at=_database_utc(row.started_at, field_name="started_at"),
                ended_at=(
                    _database_utc(row.ended_at, field_name="ended_at")
                    if row.ended_at is not None
                    else None
                ),
            )
            for row in rows
        )

    def list_interaction_events(self) -> tuple[InteractionEvent, ...]:
        participant_rows = self._session.execute(
            select(InteractionParticipantRecord).order_by(
                InteractionParticipantRecord.interaction_event_id,
                InteractionParticipantRecord.person_id,
            )
        ).scalars()
        participants_by_event: dict[UUID, list[UUID]] = defaultdict(list)
        for row in participant_rows:
            participants_by_event[row.interaction_event_id].append(row.person_id)

        event_rows = self._session.execute(
            select(InteractionEventRecord).order_by(
                InteractionEventRecord.occurred_at,
                InteractionEventRecord.id,
            )
        ).scalars()
        return tuple(
            self._interaction_to_domain(row, tuple(participants_by_event[row.id]))
            for row in event_rows
        )

    def get_interaction_by_source(
        self,
        source_system: str,
        external_event_id: str,
    ) -> InteractionEvent | None:
        row = self._session.execute(
            select(InteractionEventRecord).where(
                InteractionEventRecord.source_system == source_system.casefold(),
                InteractionEventRecord.external_event_id == external_event_id,
            )
        ).scalar_one_or_none()
        if row is None:
            return None
        participants = tuple(
            self._session.execute(
                select(InteractionParticipantRecord.person_id)
                .where(InteractionParticipantRecord.interaction_event_id == row.id)
                .order_by(InteractionParticipantRecord.person_id)
            ).scalars()
        )
        return self._interaction_to_domain(row, participants)

    def add_interaction_event(self, event: InteractionEvent) -> None:
        self._session.add(
            InteractionEventRecord(
                id=event.id,
                occurred_at=event.occurred_at,
                channel=event.channel,
                type=event.type,
                source=event.source,
                confidence=event.confidence.value,
                created_at=event.created_at,
                conversation_participant_count=event.conversation_participant_count,
                duration_bucket=event.duration_bucket,
                activity_id=event.activity_id,
                community_id=event.community_id,
                project_id=event.project_id,
                initiator_person_id=event.initiator_person_id,
                created_by_person_id=event.created_by_person_id,
                source_system=event.source_system,
                external_event_id=event.external_event_id,
                context_tag=event.context_tag,
                business_context_ref=event.business_context_ref,
            )
        )
        self._session.add_all(
            InteractionParticipantRecord(
                interaction_event_id=event.id,
                person_id=person_id,
            )
            for person_id in event.participant_ids
        )
        self._session.flush()

    def list_interaction_events_for(self, person_id: UUID) -> tuple[InteractionEvent, ...]:
        event_ids = tuple(
            self._session.execute(
                select(InteractionParticipantRecord.interaction_event_id).where(
                    InteractionParticipantRecord.person_id == person_id
                )
            ).scalars()
        )
        if not event_ids:
            return ()

        participants_by_event: dict[UUID, list[UUID]] = defaultdict(list)
        participant_rows = self._session.execute(
            select(InteractionParticipantRecord)
            .where(InteractionParticipantRecord.interaction_event_id.in_(event_ids))
            .order_by(
                InteractionParticipantRecord.interaction_event_id,
                InteractionParticipantRecord.person_id,
            )
        ).scalars()
        for row in participant_rows:
            participants_by_event[row.interaction_event_id].append(row.person_id)

        event_rows = self._session.execute(
            select(InteractionEventRecord)
            .where(InteractionEventRecord.id.in_(event_ids))
            .order_by(InteractionEventRecord.occurred_at.desc(), InteractionEventRecord.id)
        ).scalars()
        return tuple(
            self._interaction_to_domain(row, tuple(participants_by_event[row.id]))
            for row in event_rows
        )

    def list_interaction_events_for_pair(
        self,
        pair: PersonPair,
    ) -> tuple[InteractionEvent, ...]:
        event_ids = tuple(
            self._session.execute(
                select(InteractionParticipantRecord.interaction_event_id)
                .where(
                    InteractionParticipantRecord.person_id.in_((pair.person_a_id, pair.person_b_id))
                )
                .group_by(InteractionParticipantRecord.interaction_event_id)
                .having(func.count(InteractionParticipantRecord.person_id) == 2)
            ).scalars()
        )
        if not event_ids:
            return ()

        participants_by_event: dict[UUID, list[UUID]] = defaultdict(list)
        participant_rows = self._session.execute(
            select(InteractionParticipantRecord)
            .where(InteractionParticipantRecord.interaction_event_id.in_(event_ids))
            .order_by(
                InteractionParticipantRecord.interaction_event_id,
                InteractionParticipantRecord.person_id,
            )
        ).scalars()
        for row in participant_rows:
            participants_by_event[row.interaction_event_id].append(row.person_id)

        event_rows = self._session.execute(
            select(InteractionEventRecord)
            .where(InteractionEventRecord.id.in_(event_ids))
            .order_by(
                InteractionEventRecord.occurred_at,
                InteractionEventRecord.id,
            )
        ).scalars()
        return tuple(
            self._interaction_to_domain(row, tuple(participants_by_event[row.id]))
            for row in event_rows
        )

    @staticmethod
    def _interaction_to_domain(
        row: InteractionEventRecord,
        participant_ids: tuple[UUID, ...],
    ) -> InteractionEvent:
        return InteractionEvent(
            id=row.id,
            occurred_at=_database_utc(row.occurred_at, field_name="occurred_at"),
            channel=row.channel,
            type=row.type,
            participant_ids=participant_ids,
            source=row.source,
            confidence=Confidence(row.confidence),
            created_at=_database_utc(row.created_at, field_name="created_at"),
            conversation_participant_count=row.conversation_participant_count,
            duration_bucket=row.duration_bucket,
            activity_id=row.activity_id,
            community_id=row.community_id,
            project_id=row.project_id,
            initiator_person_id=row.initiator_person_id,
            created_by_person_id=row.created_by_person_id,
            source_system=row.source_system,
            external_event_id=row.external_event_id,
            context_tag=row.context_tag,
            business_context_ref=row.business_context_ref,
        )

    def relationship_contexts(
        self,
        pairs: Iterable[PersonPair],
        *,
        calculated_at: datetime,
    ) -> Mapping[PersonPair, RelationshipContext]:
        calculation_time = normalize_utc(calculated_at, field_name="calculated_at")
        canonical_pairs = tuple(pairs)

        organizations: dict[UUID, UUID | None] = {
            person_id: organization_id
            for person_id, organization_id in self._session.execute(
                select(PersonRecord.id, PersonRecord.primary_organization_unit_id)
            )
        }

        communities_by_person: dict[UUID, set[UUID]] = defaultdict(set)
        community_rows = self._session.execute(
            select(
                CommunityMembershipRecord.person_id,
                CommunityMembershipRecord.community_id,
            ).where(
                CommunityMembershipRecord.joined_at <= calculation_time,
                or_(
                    CommunityMembershipRecord.left_at.is_(None),
                    CommunityMembershipRecord.left_at >= calculation_time,
                ),
            )
        )
        for person_id, community_id in community_rows:
            communities_by_person[person_id].add(community_id)

        activities_by_person: dict[UUID, set[UUID]] = defaultdict(set)
        activity_rows = self._session.execute(
            select(PersonActivityRecord.person_id, PersonActivityRecord.activity_id).where(
                PersonActivityRecord.declared_at <= calculation_time,
                PersonActivityRecord.visibility != Visibility.PRIVATE,
            )
        )
        for person_id, activity_id in activity_rows:
            activities_by_person[person_id].add(activity_id)

        projects_by_person: dict[UUID, set[UUID]] = defaultdict(set)
        project_rows = self._session.execute(
            select(
                ProjectParticipationRecord.person_id,
                ProjectParticipationRecord.project_id,
            ).where(ProjectParticipationRecord.started_at <= calculation_time)
        )
        for person_id, project_id in project_rows:
            projects_by_person[person_id].add(project_id)

        return {
            pair: RelationshipContext(
                shared_community_count=len(
                    communities_by_person[pair.person_a_id]
                    & communities_by_person[pair.person_b_id]
                ),
                shared_activity_count=len(
                    activities_by_person[pair.person_a_id] & activities_by_person[pair.person_b_id]
                ),
                shared_project_count=len(
                    projects_by_person[pair.person_a_id] & projects_by_person[pair.person_b_id]
                ),
                same_primary_organization=(
                    organizations.get(pair.person_a_id) is not None
                    and organizations.get(pair.person_a_id) == organizations.get(pair.person_b_id)
                ),
            )
            for pair in canonical_pairs
        }

    def counts(self) -> dict[str, int]:
        return {
            record_type.__tablename__: self._session.scalar(
                select(func.count()).select_from(record_type)
            )
            or 0
            for record_type in SOURCE_RECORD_TYPES
        }


class SqlAlchemyRelationshipProfileRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def clear_all(self) -> None:
        self._session.execute(delete(RelationshipProfileRecord))

    def replace_all(self, profiles: Iterable[RelationshipProfile]) -> None:
        self.clear_all()
        self._session.add_all(
            RelationshipProfileRecord(
                person_a_id=profile.pair.person_a_id,
                person_b_id=profile.pair.person_b_id,
                current_activation=profile.current_activation,
                historical_depth=profile.historical_depth,
                digital_evidence=profile.digital_evidence,
                analog_evidence=profile.analog_evidence,
                social_context=profile.social_context,
                reciprocity=profile.reciprocity,
                channel_diversity=profile.channel_diversity,
                relationship_strength=profile.relationship_strength,
                state=profile.state,
                first_meaningful_interaction_at=profile.first_meaningful_interaction_at,
                last_meaningful_interaction_at=profile.last_meaningful_interaction_at,
                expected_cadence_days=profile.expected_cadence_days,
                dormancy_ratio=profile.dormancy_ratio,
                data_confidence=profile.data_confidence,
                model_version=profile.model_version,
                calculated_at=profile.calculated_at,
            )
            for profile in profiles
        )
        self._session.flush()

    def get(self, pair: PersonPair) -> RelationshipProfile | None:
        record = self._session.get(
            RelationshipProfileRecord,
            (pair.person_a_id, pair.person_b_id),
        )
        return self._to_domain(record) if record is not None else None

    def upsert(self, profile: RelationshipProfile) -> None:
        record = self._session.get(
            RelationshipProfileRecord,
            (profile.pair.person_a_id, profile.pair.person_b_id),
        )
        if record is None:
            record = RelationshipProfileRecord(
                person_a_id=profile.pair.person_a_id,
                person_b_id=profile.pair.person_b_id,
                current_activation=profile.current_activation,
                historical_depth=profile.historical_depth,
                digital_evidence=profile.digital_evidence,
                analog_evidence=profile.analog_evidence,
                social_context=profile.social_context,
                reciprocity=profile.reciprocity,
                channel_diversity=profile.channel_diversity,
                relationship_strength=profile.relationship_strength,
                state=profile.state,
                first_meaningful_interaction_at=profile.first_meaningful_interaction_at,
                last_meaningful_interaction_at=profile.last_meaningful_interaction_at,
                expected_cadence_days=profile.expected_cadence_days,
                dormancy_ratio=profile.dormancy_ratio,
                data_confidence=profile.data_confidence,
                model_version=profile.model_version,
                calculated_at=profile.calculated_at,
            )
            self._session.add(record)
        else:
            record.current_activation = profile.current_activation
            record.historical_depth = profile.historical_depth
            record.digital_evidence = profile.digital_evidence
            record.analog_evidence = profile.analog_evidence
            record.social_context = profile.social_context
            record.reciprocity = profile.reciprocity
            record.channel_diversity = profile.channel_diversity
            record.relationship_strength = profile.relationship_strength
            record.state = profile.state
            record.first_meaningful_interaction_at = profile.first_meaningful_interaction_at
            record.last_meaningful_interaction_at = profile.last_meaningful_interaction_at
            record.expected_cadence_days = profile.expected_cadence_days
            record.dormancy_ratio = profile.dormancy_ratio
            record.data_confidence = profile.data_confidence
            record.model_version = profile.model_version
            record.calculated_at = profile.calculated_at
        self._session.flush()

    def list_all(self) -> tuple[RelationshipProfile, ...]:
        records = self._session.execute(
            select(RelationshipProfileRecord).order_by(
                RelationshipProfileRecord.person_a_id,
                RelationshipProfileRecord.person_b_id,
            )
        ).scalars()
        return tuple(self._to_domain(record) for record in records)

    def list_profiles_for(self, person_id: UUID) -> tuple[RelationshipProfile, ...]:
        records = self._session.execute(
            select(RelationshipProfileRecord)
            .where(
                or_(
                    RelationshipProfileRecord.person_a_id == person_id,
                    RelationshipProfileRecord.person_b_id == person_id,
                )
            )
            .order_by(
                RelationshipProfileRecord.person_a_id,
                RelationshipProfileRecord.person_b_id,
            )
        ).scalars()
        return tuple(self._to_domain(record) for record in records)

    def count(self) -> int:
        return (
            self._session.scalar(select(func.count()).select_from(RelationshipProfileRecord)) or 0
        )

    @staticmethod
    def _to_domain(record: RelationshipProfileRecord) -> RelationshipProfile:
        return RelationshipProfile(
            pair=PersonPair(record.person_a_id, record.person_b_id),
            current_activation=record.current_activation,
            historical_depth=record.historical_depth,
            digital_evidence=record.digital_evidence,
            analog_evidence=record.analog_evidence,
            social_context=record.social_context,
            reciprocity=record.reciprocity,
            channel_diversity=record.channel_diversity,
            relationship_strength=record.relationship_strength,
            state=record.state,
            first_meaningful_interaction_at=_database_utc(
                record.first_meaningful_interaction_at,
                field_name="first_meaningful_interaction_at",
            ),
            last_meaningful_interaction_at=_database_utc(
                record.last_meaningful_interaction_at,
                field_name="last_meaningful_interaction_at",
            ),
            expected_cadence_days=record.expected_cadence_days,
            dormancy_ratio=record.dormancy_ratio,
            data_confidence=record.data_confidence,
            model_version=record.model_version,
            calculated_at=_database_utc(record.calculated_at, field_name="calculated_at"),
        )


def _row_to_feedback(row: RecommendationFeedbackRecord) -> RecommendationFeedbackEvent:
    return RecommendationFeedbackEvent(
        id=row.id,
        current_person_id=row.current_person_id,
        subject_person_id=row.subject_person_id,
        category=RecommendationType(row.category),
        reason_code=RecommendationReasonCode(row.reason_code),
        feedback_type=RecommendationFeedbackType(row.feedback_type),
        occurred_at=_database_utc(row.occurred_at, field_name="occurred_at"),
        client_request_id=row.client_request_id,
    )


class RecommendationFeedbackRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def find_by_idempotency_key(
        self, current_person_id: UUID, client_request_id: str
    ) -> RecommendationFeedbackEvent | None:
        row = self._session.execute(
            select(RecommendationFeedbackRecord).where(
                RecommendationFeedbackRecord.current_person_id == current_person_id,
                RecommendationFeedbackRecord.client_request_id == client_request_id,
            )
        ).scalar_one_or_none()
        return _row_to_feedback(row) if row is not None else None

    def add(self, event: RecommendationFeedbackEvent) -> None:
        self._session.add(
            RecommendationFeedbackRecord(
                id=event.id,
                current_person_id=event.current_person_id,
                subject_person_id=event.subject_person_id,
                category=event.category,
                reason_code=event.reason_code,
                feedback_type=event.feedback_type,
                occurred_at=event.occurred_at,
                client_request_id=event.client_request_id,
            )
        )
        self._session.flush()

    def list_for_person(self, current_person_id: UUID) -> tuple[RecommendationFeedbackEvent, ...]:
        rows = self._session.execute(
            select(RecommendationFeedbackRecord)
            .where(RecommendationFeedbackRecord.current_person_id == current_person_id)
            .order_by(RecommendationFeedbackRecord.occurred_at)
        ).scalars()
        return tuple(_row_to_feedback(row) for row in rows)


class CollaborationOutcomeRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(
        self,
        *,
        event_id: UUID,
        actor_person_id: UUID,
        event_type: str,
        team_member_ids: list[UUID],
        context_skill_ids: list[UUID],
        preferred_location: str | None,
        team_id: str | None,
        recorded_at: datetime,
    ) -> None:
        import json

        self._session.add(
            CollaborationOutcomeEventRecord(
                id=event_id,
                actor_person_id=actor_person_id,
                event_type=event_type,
                team_member_ids=json.dumps([str(uid) for uid in team_member_ids]),
                context_skill_ids=json.dumps([str(uid) for uid in context_skill_ids]),
                preferred_location=preferred_location,
                team_id=team_id,
                recorded_at=recorded_at,
            )
        )
        self._session.flush()


_VIEW_THROTTLE_SECONDS = 3600  # 同一閲覧者からの記録は1時間に1回まで
_VIEW_WINDOW_DAYS = 30


class ProfileViewRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def is_sharing(self, person_id: UUID) -> bool:
        return self._session.get(ProfileViewConsentRecord, person_id) is not None

    def set_sharing(self, person_id: UUID, *, enabled: bool, at: datetime) -> None:
        """Opting out also erases every view this person made or received: nothing is kept."""
        row = self._session.get(ProfileViewConsentRecord, person_id)
        if enabled:
            if row is None:
                self._session.add(ProfileViewConsentRecord(person_id=person_id, consented_at=at))
            return
        if row is not None:
            self._session.delete(row)
        self._session.execute(
            delete(ProfileViewRecord).where(
                or_(
                    ProfileViewRecord.viewer_id == person_id,
                    ProfileViewRecord.viewed_person_id == person_id,
                )
            )
        )

    def record_view(self, *, viewer_id: UUID, viewed_person_id: UUID, viewed_at: datetime) -> None:
        """Kept only when both people agreed to it. Otherwise nothing is written."""
        if viewer_id == viewed_person_id:
            return
        if not (self.is_sharing(viewer_id) and self.is_sharing(viewed_person_id)):
            return
        throttle_cutoff = viewed_at.replace(
            tzinfo=UTC if viewed_at.utcoffset() is None else viewed_at.tzinfo
        )
        from datetime import timedelta

        throttle_cutoff = viewed_at - timedelta(seconds=_VIEW_THROTTLE_SECONDS)
        recent = self._session.execute(
            select(ProfileViewRecord.viewer_id)
            .where(
                ProfileViewRecord.viewer_id == viewer_id,
                ProfileViewRecord.viewed_person_id == viewed_person_id,
                ProfileViewRecord.viewed_at >= throttle_cutoff,
            )
            .limit(1)
        ).scalar_one_or_none()
        if recent is not None:
            return
        self._session.add(
            ProfileViewRecord(
                viewer_id=viewer_id,
                viewed_person_id=viewed_person_id,
                viewed_at=viewed_at,
            )
        )
        self._session.flush()

    def list_recent_viewers(
        self, viewed_person_id: UUID, *, limit: int = 50
    ) -> tuple[tuple[UUID, datetime], ...]:
        from datetime import timedelta

        window_cutoff = datetime.now(UTC) - timedelta(days=_VIEW_WINDOW_DAYS)
        subq = (
            select(
                ProfileViewRecord.viewer_id,
                func.max(ProfileViewRecord.viewed_at).label("latest_view"),
            )
            .where(
                ProfileViewRecord.viewed_person_id == viewed_person_id,
                ProfileViewRecord.viewed_at >= window_cutoff,
                ProfileViewRecord.viewer_id.in_(select(ProfileViewConsentRecord.person_id)),
            )
            .group_by(ProfileViewRecord.viewer_id)
            .subquery()
        )
        rows = self._session.execute(
            select(subq.c.viewer_id, subq.c.latest_view)
            .order_by(subq.c.latest_view.desc())
            .limit(limit)
        ).all()
        return tuple(
            (row.viewer_id, _database_utc(row.latest_view, field_name="viewed_at")) for row in rows
        )
