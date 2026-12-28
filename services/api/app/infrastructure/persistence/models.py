from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy import (
    Enum as SqlEnum,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.enums import (
    DurationBucket,
    HireType,
    InteractionChannel,
    InteractionSource,
    InteractionType,
    RelationshipState,
    Visibility,
)
from app.infrastructure.database import Base

HIRE_TYPE_ENUM = SqlEnum(
    HireType,
    name="hire_type",
    native_enum=False,
    create_constraint=True,
    validate_strings=True,
    length=16,
)
VISIBILITY_ENUM = SqlEnum(
    Visibility,
    name="visibility",
    native_enum=False,
    create_constraint=True,
    validate_strings=True,
    length=16,
)
INTERACTION_CHANNEL_ENUM = SqlEnum(
    InteractionChannel,
    name="interaction_channel",
    native_enum=False,
    create_constraint=True,
    validate_strings=True,
    length=16,
)
INTERACTION_TYPE_ENUM = SqlEnum(
    InteractionType,
    name="interaction_type",
    native_enum=False,
    create_constraint=True,
    validate_strings=True,
    length=24,
)
INTERACTION_SOURCE_ENUM = SqlEnum(
    InteractionSource,
    name="interaction_source",
    native_enum=False,
    create_constraint=True,
    validate_strings=True,
    length=24,
)
DURATION_BUCKET_ENUM = SqlEnum(
    DurationBucket,
    name="duration_bucket",
    native_enum=False,
    create_constraint=True,
    validate_strings=True,
    length=16,
)
RELATIONSHIP_STATE_ENUM = SqlEnum(
    RelationshipState,
    name="relationship_state",
    native_enum=False,
    create_constraint=True,
    validate_strings=True,
    length=16,
)


class OrganizationUnitRecord(Base):
    __tablename__ = "organization_units"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)


class PersonRecord(Base):
    __tablename__ = "people"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    hire_type: Mapped[HireType] = mapped_column(HIRE_TYPE_ENUM, nullable=False)
    primary_organization_unit_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organization_units.id", ondelete="SET NULL"),
        nullable=True,
    )
    role: Mapped[str | None] = mapped_column(String(255), nullable=True)
    career_level: Mapped[str | None] = mapped_column(String(255), nullable=True)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)

    __table_args__ = (Index("ix_people_primary_organization", "primary_organization_unit_id"),)


class PersonExternalIdentifierRecord(Base):
    __tablename__ = "person_external_identifiers"

    person_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("people.id", ondelete="CASCADE"),
        primary_key=True,
    )
    source_system: Mapped[str] = mapped_column(String(100), primary_key=True)
    external_id: Mapped[str] = mapped_column(String(255), primary_key=True)

    __table_args__ = (
        UniqueConstraint(
            "source_system",
            "external_id",
            name="uq_person_external_identifiers_source_external",
        ),
    )


class CommunityRecord(Base):
    __tablename__ = "communities"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)


class CommunityMembershipRecord(Base):
    __tablename__ = "community_memberships"

    person_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("people.id", ondelete="CASCADE"),
        primary_key=True,
    )
    community_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("communities.id", ondelete="CASCADE"),
        primary_key=True,
    )
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    left_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "left_at IS NULL OR left_at >= joined_at",
            name="membership_interval",
        ),
    )


class ActivityRecord(Base):
    __tablename__ = "activities"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)


class PersonActivityRecord(Base):
    __tablename__ = "person_activities"

    person_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("people.id", ondelete="CASCADE"),
        primary_key=True,
    )
    activity_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("activities.id", ondelete="CASCADE"),
        primary_key=True,
    )
    declared_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    visibility: Mapped[Visibility] = mapped_column(VISIBILITY_ENUM, nullable=False)


class SkillRecord(Base):
    __tablename__ = "skills"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)


class PersonSkillRecord(Base):
    __tablename__ = "person_skills"

    person_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("people.id", ondelete="CASCADE"),
        primary_key=True,
    )
    skill_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("skills.id", ondelete="CASCADE"),
        primary_key=True,
    )
    declared_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_public: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class ProfileViewRecord(Base):
    __tablename__ = "profile_views"

    viewer_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("people.id", ondelete="CASCADE"),
        primary_key=True,
    )
    viewed_person_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("people.id", ondelete="CASCADE"),
        primary_key=True,
    )
    viewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, primary_key=True
    )

    __table_args__ = (Index("ix_profile_views_viewed_person_id", "viewed_person_id"),)


class ProfileViewConsentRecord(Base):
    """A person who agreed to see, and be seen by, other agreeing people. No row means no."""

    __tablename__ = "profile_view_consents"

    person_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("people.id", ondelete="CASCADE"),
        primary_key=True,
    )
    consented_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ProjectContextRecord(Base):
    __tablename__ = "project_contexts"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "ended_at IS NULL OR ended_at >= started_at",
            name="project_interval",
        ),
    )


class ProjectParticipationRecord(Base):
    __tablename__ = "project_participations"

    person_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("people.id", ondelete="CASCADE"),
        primary_key=True,
    )
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("project_contexts.id", ondelete="CASCADE"),
        primary_key=True,
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "ended_at IS NULL OR ended_at >= started_at",
            name="participation_interval",
        ),
    )


class InteractionEventRecord(Base):
    __tablename__ = "interaction_events"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    channel: Mapped[InteractionChannel] = mapped_column(
        INTERACTION_CHANNEL_ENUM,
        nullable=False,
    )
    type: Mapped[InteractionType] = mapped_column(INTERACTION_TYPE_ENUM, nullable=False)
    source: Mapped[InteractionSource] = mapped_column(INTERACTION_SOURCE_ENUM, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    conversation_participant_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_bucket: Mapped[DurationBucket | None] = mapped_column(
        DURATION_BUCKET_ENUM,
        nullable=True,
    )
    activity_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("activities.id"),
        nullable=True,
    )
    community_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("communities.id"),
        nullable=True,
    )
    project_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("project_contexts.id"),
        nullable=True,
    )
    initiator_person_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("people.id"),
        nullable=True,
    )
    created_by_person_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("people.id"),
        nullable=True,
    )
    source_system: Mapped[str | None] = mapped_column(String(100), nullable=True)
    external_event_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    context_tag: Mapped[str | None] = mapped_column(String(32), nullable=True)
    business_context_ref: Mapped[str | None] = mapped_column(String(200), nullable=True)

    __table_args__ = (
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="confidence_unit"),
        CheckConstraint("created_at >= occurred_at", name="created_after_occurrence"),
        CheckConstraint(
            "conversation_participant_count IS NULL OR conversation_participant_count >= 2",
            name="conversation_participants_minimum",
        ),
        CheckConstraint(
            "(source_system IS NULL AND external_event_id IS NULL) OR "
            "(source_system IS NOT NULL AND external_event_id IS NOT NULL)",
            name="source_identifier_complete",
        ),
        UniqueConstraint(
            "source_system",
            "external_event_id",
            name="uq_interaction_events_source_external",
        ),
        Index("ix_interaction_events_occurred_at", "occurred_at"),
    )


class InteractionParticipantRecord(Base):
    __tablename__ = "interaction_participants"

    interaction_event_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("interaction_events.id", ondelete="CASCADE"),
        primary_key=True,
    )
    person_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("people.id", ondelete="CASCADE"),
        primary_key=True,
    )

    __table_args__ = (Index("ix_interaction_participants_person", "person_id"),)


class UserRelationshipFeedbackRecord(Base):
    __tablename__ = "user_relationship_feedback"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    person_a_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("people.id", ondelete="CASCADE"),
        nullable=False,
    )
    person_b_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("people.id", ondelete="CASCADE"),
        nullable=False,
    )
    created_by_person_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("people.id", ondelete="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("person_a_id < person_b_id", name="canonical_pair"),
        CheckConstraint(
            "created_by_person_id = person_a_id OR created_by_person_id = person_b_id",
            name="creator_in_pair",
        ),
        Index(
            "ix_user_relationship_feedback_pair",
            "person_a_id",
            "person_b_id",
        ),
    )


class RecommendationFeedbackRecord(Base):
    __tablename__ = "recommendation_feedback_events"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    current_person_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("people.id", ondelete="CASCADE"),
        nullable=False,
    )
    subject_person_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("people.id", ondelete="CASCADE"),
        nullable=False,
    )
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(64), nullable=False)
    feedback_type: Mapped[str] = mapped_column(String(32), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    client_request_id: Mapped[str] = mapped_column(String(128), nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "current_person_id",
            "client_request_id",
            # The names the migration (20260812_0003) gave them; `alembic check` compares names.
            name="uq_recommendation_feedback_events_current_person_id",
        ),
        Index(
            "ix_recommendation_feedback_events_current_person_id",
            "current_person_id",
            "occurred_at",
        ),
    )


class RelationshipProfileRecord(Base):
    __tablename__ = "relationship_profiles"

    person_a_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("people.id", ondelete="CASCADE"),
        primary_key=True,
    )
    person_b_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("people.id", ondelete="CASCADE"),
        primary_key=True,
    )
    current_activation: Mapped[float] = mapped_column(Float, nullable=False)
    historical_depth: Mapped[float] = mapped_column(Float, nullable=False)
    digital_evidence: Mapped[float] = mapped_column(Float, nullable=False)
    analog_evidence: Mapped[float] = mapped_column(Float, nullable=False)
    social_context: Mapped[float] = mapped_column(Float, nullable=False)
    reciprocity: Mapped[float] = mapped_column(Float, nullable=False)
    channel_diversity: Mapped[float] = mapped_column(Float, nullable=False)
    relationship_strength: Mapped[float] = mapped_column(Float, nullable=False)
    state: Mapped[RelationshipState] = mapped_column(RELATIONSHIP_STATE_ENUM, nullable=False)
    first_meaningful_interaction_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    last_meaningful_interaction_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    expected_cadence_days: Mapped[float] = mapped_column(Float, nullable=False)
    dormancy_ratio: Mapped[float] = mapped_column(Float, nullable=False)
    data_confidence: Mapped[float] = mapped_column(Float, nullable=False)
    model_version: Mapped[str] = mapped_column(String(100), nullable=False)
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("person_a_id < person_b_id", name="canonical_pair"),
        CheckConstraint(
            "current_activation >= 0 AND current_activation <= 1",
            name="current_activation_unit",
        ),
        CheckConstraint(
            "historical_depth >= 0 AND historical_depth <= 1",
            name="historical_depth_unit",
        ),
        CheckConstraint(
            "digital_evidence >= 0 AND digital_evidence <= 1",
            name="digital_evidence_unit",
        ),
        CheckConstraint(
            "analog_evidence >= 0 AND analog_evidence <= 1",
            name="analog_evidence_unit",
        ),
        CheckConstraint(
            "social_context >= 0 AND social_context <= 1",
            name="social_context_unit",
        ),
        CheckConstraint("reciprocity >= 0 AND reciprocity <= 1", name="reciprocity_unit"),
        CheckConstraint(
            "channel_diversity >= 0 AND channel_diversity <= 1",
            name="channel_diversity_unit",
        ),
        CheckConstraint(
            "relationship_strength >= 0 AND relationship_strength <= 1",
            name="relationship_strength_unit",
        ),
        CheckConstraint(
            "data_confidence >= 0 AND data_confidence <= 1",
            name="data_confidence_unit",
        ),
        CheckConstraint("expected_cadence_days > 0", name="positive_cadence"),
        CheckConstraint("dormancy_ratio >= 0", name="nonnegative_dormancy"),
        CheckConstraint(
            "first_meaningful_interaction_at <= last_meaningful_interaction_at",
            name="meaningful_interval",
        ),
        CheckConstraint(
            "last_meaningful_interaction_at <= calculated_at",
            name="calculated_after_interaction",
        ),
        Index("ix_relationship_profiles_state", "state"),
        Index("ix_relationship_profiles_model_version", "model_version"),
    )


class CollaborationOutcomeEventRecord(Base):
    __tablename__ = "collaboration_outcome_events"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    actor_person_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("people.id", ondelete="CASCADE"),
        nullable=False,
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    team_member_ids: Mapped[str] = mapped_column(Text, nullable=False)
    context_skill_ids: Mapped[str] = mapped_column(Text, nullable=False)
    preferred_location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    team_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("ix_collaboration_outcome_events_actor", "actor_person_id"),
        Index("ix_collaboration_outcome_events_type", "event_type"),
    )


class TsteScenarioRunRecord(Base):
    """Stored TSTE run (HC-T7). Standalone table: no foreign keys into relationship data."""

    __tablename__ = "tste_scenario_runs"

    run_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(String(64), nullable=False)
    snapshot_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)


class TsteDecisionRecord(Base):
    """Append-only human decision (HC-T5/T7). No foreign keys into relationship data."""

    __tablename__ = "tste_decisions"

    decision_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)


class TsteConfirmationRecord(Base):
    __tablename__ = "tste_decision_confirmations"

    confirmation_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    decision_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)


class TsteAuditEventRecord(Base):
    """Structured access/decision events. Never stores free text written by people."""

    __tablename__ = "tste_audit_events"

    event_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    actor_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    payload: Mapped[str] = mapped_column(Text, nullable=False)


class TsteSharedPreferenceRecord(Base):
    """A person's own disclosure choices (data class B). One row per dataset and person."""

    __tablename__ = "tste_person_preferences"

    record_key: Mapped[str] = mapped_column(String(160), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)


class TsteSupportOfferRecord(Base):
    __tablename__ = "tste_support_offers"

    offer_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)


class TsteRoleCardRecord(Base):
    __tablename__ = "tste_role_cards"

    record_key: Mapped[str] = mapped_column(String(160), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)


class TsteSupportRequestRecord(Base):
    __tablename__ = "tste_support_requests"

    request_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    # Compared on every write, so a change based on an older read never wins (ADR-024 Q-5).
    revision: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")


class TsteIdempotencyRecord(Base):
    """A write that was done under a retry key (ADR-024 Q-5). Codes and hashes only.

    The key is hashed with who sent it and what they did, so one caller's key never matches
    another's. The body is kept only as a hash, to tell a true retry from a different request.
    """

    __tablename__ = "tste_idempotency_keys"

    key_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    operation: Mapped[str] = mapped_column(String(40), nullable=False)
    body_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    target_id: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )


class TsteReviewCycleRecord(Base):
    """One version of a review cycle's fixed scope (ADR-024 Q-2). Appended, never changed."""

    __tablename__ = "tste_review_cycles"
    __table_args__ = (
        UniqueConstraint("dataset_id", "cycle_id", "version", name="uq_tste_review_cycles_version"),
    )

    record_key: Mapped[str] = mapped_column(String(160), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    cycle_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)


class DfiRequestRecord(Base):
    """A judgment request (DFI, ADR-018). Standalone: no foreign keys into other contexts."""

    __tablename__ = "dfi_requests"

    request_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    requester_ref: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)


class DfiTaskPlanRecord(Base):
    """What a PL declared about a task: dependencies, the level it needs, a due date (S-2b).

    One row per task. Standalone: no foreign keys. The payload is a TaskPlan, never about a person.
    """

    __tablename__ = "dfi_task_plans"

    task_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_ref: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)


class DfiEventRecord(Base):
    """Append-only state history. Structured fields only; nothing a person wrote."""

    __tablename__ = "dfi_events"

    event_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    request_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)


class DfiAuditEventRecord(Base):
    """Structured access events (allowed and denied). Never stores free text."""

    __tablename__ = "dfi_audit_events"

    event_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    payload: Mapped[str] = mapped_column(Text, nullable=False)


class JournalEntryRecord(Base):
    """One line of a member's own Learning Journal. Every read names the member (ADR-021 S-4b).

    Free text the member wrote for themself. Nothing here is read for anyone else, and nothing
    refers to another table.
    """

    __tablename__ = "journal_entries"

    actor_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    entry_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    entry_on: Mapped[date] = mapped_column(Date, nullable=False)
    learned: Mapped[str] = mapped_column(Text, nullable=False)
    next_step: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )


class JournalAuditEventRecord(Base):
    """Structured access events (allowed and denied). Never stores what a person wrote."""

    __tablename__ = "journal_audit_events"

    event_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    payload: Mapped[str] = mapped_column(Text, nullable=False)


class GrowthProfileRecord(Base):
    """A member's own Growth Studio profile: one row per member (ADR-022 P-1).

    Lines the member wrote for themself. Nothing here is read for anyone else, and nothing
    refers to another table.
    """

    __tablename__ = "growth_profiles"

    actor_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    support_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    focus: Mapped[str] = mapped_column(Text, nullable=False)
    experiences: Mapped[str] = mapped_column(Text, nullable=False)
    chosen_opportunities: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )


class GrowthAuditEventRecord(Base):
    """Structured access events (allowed and denied). Never stores what a person wrote."""

    __tablename__ = "growth_audit_events"

    event_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    payload: Mapped[str] = mapped_column(Text, nullable=False)


class TciAuditEventRecord(Base):
    """Structured access events (allowed and denied). Never stores what a person was shown."""

    __tablename__ = "tci_audit_events"

    event_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    payload: Mapped[str] = mapped_column(Text, nullable=False)


class TciFeedbackRecord(Base):
    """What one member said about one recommendation. Read back only for that member."""

    __tablename__ = "tci_feedback"

    actor_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    recommendation_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    label: Mapped[str] = mapped_column(String(16), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class TciPreferenceRecord(Base):
    """Which kinds of recommendation a member chose to see. One row per member."""

    __tablename__ = "tci_preferences"

    actor_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    shown_kinds: Mapped[str] = mapped_column(String(64), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class TciOnboardingOwnItemRecord(Base):
    """An item a member added to their own 30-day plan. Read back only for that member."""

    __tablename__ = "tci_onboarding_own_items"

    actor_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    item_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    phase: Mapped[str] = mapped_column(String(16), nullable=False)
    text: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class TciOnboardingCheckRecord(Base):
    """A box a member ticked on their own plan. The row exists while it is ticked."""

    __tablename__ = "tci_onboarding_checks"

    actor_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    item_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class IraParticipantRecord(Base):
    """Someone who agreed to take part in the recommendation-effect measurement (ADR-019).

    Only a pseudonym and a cohort. The key that makes the pseudonym is not in the database.
    """

    __tablename__ = "ira_participants"

    pseudonym: Mapped[str] = mapped_column(String(32), primary_key=True)
    cohort: Mapped[str] = mapped_column(String(16), nullable=False)
    registered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class IraWindowRecord(Base):
    """One participant's two yes/no facts for one observation window. Deleted when it closes."""

    __tablename__ = "ira_windows"

    pseudonym: Mapped[str] = mapped_column(String(32), primary_key=True)
    arm: Mapped[str] = mapped_column(String(16), nullable=False)
    cohort: Mapped[str] = mapped_column(String(16), nullable=False)
    opened_on: Mapped[date] = mapped_column(Date, nullable=False)
    recommended: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    contacted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class IraCounterRecord(Base):
    """What the measurement keeps for good: counts per arm, cohort and month. No person."""

    __tablename__ = "ira_counters"

    arm: Mapped[str] = mapped_column(String(16), primary_key=True)
    cohort: Mapped[str] = mapped_column(String(16), primary_key=True)
    period: Mapped[str] = mapped_column(String(7), primary_key=True)
    persons: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    contacted: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class TsteIdentityLinkRecord(Base):
    """Pseudonymous login identity -> dataset person. Kept by the data owner, not the person."""

    __tablename__ = "tste_identity_links"

    actor_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    person_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
