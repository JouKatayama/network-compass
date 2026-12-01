"""The home feed's recent changes: one line per person, and a reunion keeps its own date."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.application.home_feed import HomeFeedQueryService
from app.domain.entities import Person
from app.domain.enums import (
    DurationBucket,
    HireType,
    InteractionChannel,
    InteractionSource,
    InteractionType,
    RelationshipState,
)
from app.domain.home_feed import NetworkUpdateType
from app.domain.interactions import InteractionEvent
from app.domain.relationships import RelationshipProfile
from app.domain.value_objects import Confidence, PersonPair

NOW = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
ME, OLD_FRIEND, OTHER = UUID(int=1), UUID(int=2), UUID(int=3)


def person(person_id: UUID) -> Person:
    return Person(
        id=person_id,
        display_name=f"Person {person_id.int}",
        joined_at=NOW - timedelta(days=900),
        hire_type=HireType.EXPERIENCED,
    )


def coffee(index: int, other: UUID, *, days_ago: float) -> InteractionEvent:
    occurred = NOW - timedelta(days=days_ago)
    return InteractionEvent(
        id=UUID(int=10_000 + index),
        occurred_at=occurred,
        channel=InteractionChannel.ANALOG,
        type=InteractionType.COFFEE,
        participant_ids=(ME, other),
        source=InteractionSource.SELF_REPORTED,
        confidence=Confidence(0.9),
        created_at=occurred + timedelta(minutes=1),
        duration_bucket=DurationBucket.MEDIUM,
        created_by_person_id=ME,
    )


def profile(
    other: UUID,
    state: RelationshipState,
    *,
    last_days_ago: float,
    calculated_days_ago: float = 0,
) -> RelationshipProfile:
    last = NOW - timedelta(days=last_days_ago)
    return RelationshipProfile(
        pair=PersonPair.between(ME, other),
        current_activation=0.3,
        historical_depth=0.5,
        digital_evidence=0.0,
        analog_evidence=0.3,
        social_context=0.1,
        reciprocity=0.0,
        channel_diversity=0.0,
        relationship_strength=0.4,
        state=state,
        first_meaningful_interaction_at=NOW - timedelta(days=800),
        last_meaningful_interaction_at=last,
        expected_cadence_days=60.0,
        dormancy_ratio=0.1,
        data_confidence=0.8,
        model_version="relationship-v0.1.0",
        calculated_at=NOW - timedelta(days=calculated_days_ago),
    )


class Facts:
    def __init__(self, events: tuple[InteractionEvent, ...]) -> None:
        self._events = events

    def list_people(self) -> tuple[Person, ...]:
        return (person(ME), person(OLD_FRIEND), person(OTHER))

    def list_interaction_events_for(self, person_id: UUID) -> tuple[InteractionEvent, ...]:
        return self._events


class Profiles:
    def __init__(self, *items: RelationshipProfile) -> None:
        self._items = items

    def list_profiles_for(self, person_id: UUID) -> tuple[RelationshipProfile, ...]:
        return self._items


def updates(events: tuple[InteractionEvent, ...], *items: RelationshipProfile):  # type: ignore[no-untyped-def]
    service = HomeFeedQueryService(Facts(events), Profiles(*items))
    found, _ = service.get_for_current_user(ME, now=NOW)
    return found


def test_a_reunion_is_dated_by_the_meeting_not_by_when_the_relationship_was_recalculated() -> None:
    met = profile(
        OLD_FRIEND, RelationshipState.RECONNECTED, last_days_ago=20, calculated_days_ago=0
    )
    (update,) = updates((), met)
    assert update.item.type is NetworkUpdateType.RELATIONSHIP_RECONNECTED
    assert update.item.occurred_at == NOW - timedelta(days=20)


def test_recalculating_a_reunion_older_than_the_window_does_not_bring_it_back() -> None:
    # The meeting was 45 days ago; the profile was only recomputed today.
    stale = profile(
        OLD_FRIEND, RelationshipState.RECONNECTED, last_days_ago=45, calculated_days_ago=0
    )
    assert updates((), stale) == ()


def test_a_person_met_again_is_one_line_not_two() -> None:
    """Recording a coffee with an old friend makes the pair RECONNECTED; both would say the same."""
    met = profile(OLD_FRIEND, RelationshipState.RECONNECTED, last_days_ago=2)
    (update,) = updates((coffee(1, OLD_FRIEND, days_ago=2),), met)
    assert update.item.person_id == OLD_FRIEND
    assert update.item.type is NetworkUpdateType.RELATIONSHIP_RECONNECTED


def test_several_meetings_with_the_same_person_are_one_line() -> None:
    events = (
        coffee(1, OTHER, days_ago=1),
        coffee(2, OTHER, days_ago=4),
        coffee(3, OTHER, days_ago=9),
    )
    (update,) = updates(events)
    assert update.item.person_id == OTHER
    assert update.item.occurred_at == NOW - timedelta(days=1)


def test_different_people_still_each_get_a_line_newest_first() -> None:
    events = (coffee(1, OTHER, days_ago=5), coffee(2, OLD_FRIEND, days_ago=1))
    found = updates(events)
    assert [u.item.person_id for u in found] == [OLD_FRIEND, OTHER]
