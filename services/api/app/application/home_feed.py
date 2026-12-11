from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import UUID

from app.domain.entities import Person
from app.domain.enums import RelationshipState
from app.domain.home_feed import NetworkInsight, NetworkUpdateItem, NetworkUpdateType
from app.domain.interactions import InteractionEvent
from app.domain.metrics_definitions import ACTIVE_STATES as _ACTIVE_STATES
from app.domain.metrics_definitions import REUNION_WINDOW_DAYS
from app.domain.relationships import RelationshipProfile


@dataclass(frozen=True, slots=True)
class EnrichedNetworkUpdate:
    item: NetworkUpdateItem
    display_name: str
    role: str | None
    avatar_url: str | None


_DORMANT_MIN_DAYS = 30
_DORMANT_MAX_DAYS = 90
_MAX_UPDATES = 5


class HomeFeedFactReader(Protocol):
    def list_people(self) -> tuple[Person, ...]: ...
    def list_interaction_events_for(self, person_id: UUID) -> tuple[InteractionEvent, ...]: ...


class HomeFeedProfileReader(Protocol):
    def list_profiles_for(self, person_id: UUID) -> tuple[RelationshipProfile, ...]: ...


class HomeFeedQueryService:
    def __init__(
        self,
        fact_reader: HomeFeedFactReader,
        profile_reader: HomeFeedProfileReader,
    ) -> None:
        self._fact_reader = fact_reader
        self._profile_reader = profile_reader

    def get_for_current_user(
        self,
        current_person_id: UUID,
        *,
        now: datetime | None = None,
        update_window_days: int = 14,
    ) -> tuple[tuple[EnrichedNetworkUpdate, ...], NetworkInsight]:
        now = now or datetime.now(UTC)
        people_by_id = {p.id: p for p in self._fact_reader.list_people()}
        profiles = self._profile_reader.list_profiles_for(current_person_id)
        events = self._fact_reader.list_interaction_events_for(current_person_id)

        candidates: list[tuple[datetime, EnrichedNetworkUpdate]] = []

        # INTERACTION_RECORDED: events created by current user within window
        cutoff = now - timedelta(days=update_window_days)
        for event in events:
            if event.created_by_person_id != current_person_id:
                continue
            if event.occurred_at < cutoff:
                continue
            other_id = _other_participant(event, current_person_id)
            if other_id is None:
                continue
            person = people_by_id.get(other_id)
            if person is None:
                continue
            item = NetworkUpdateItem(
                type=NetworkUpdateType.INTERACTION_RECORDED,
                person_id=other_id,
                occurred_at=event.occurred_at,
                label=f"{person.display_name}さんと交流しました",
            )
            candidates.append((event.occurred_at, _enrich(item, person)))

        reconnect_cutoff = now - timedelta(days=REUNION_WINDOW_DAYS)
        dormant_min = now - timedelta(days=_DORMANT_MAX_DAYS)
        dormant_max = now - timedelta(days=_DORMANT_MIN_DAYS)

        for profile in profiles:
            other_id = (
                profile.pair.person_b_id
                if profile.pair.person_a_id == current_person_id
                else profile.pair.person_a_id
            )
            person = people_by_id.get(other_id)
            if person is None:
                continue

            # RELATIONSHIP_RECONNECTED: dated by the meeting that ended the gap, which never moves
            # when the profile is recalculated.
            if (
                profile.state == RelationshipState.RECONNECTED
                and profile.last_meaningful_interaction_at >= reconnect_cutoff
            ):
                item = NetworkUpdateItem(
                    type=NetworkUpdateType.RELATIONSHIP_RECONNECTED,
                    person_id=other_id,
                    occurred_at=profile.last_meaningful_interaction_at,
                    label=f"{person.display_name}さんと再びつながりました",
                )
                candidates.append((profile.last_meaningful_interaction_at, _enrich(item, person)))

            # RELATIONSHIP_DORMANT: last contact drifted into dormant window
            elif (
                profile.state == RelationshipState.DORMANT
                and dormant_min <= profile.last_meaningful_interaction_at <= dormant_max
            ):
                item = NetworkUpdateItem(
                    type=NetworkUpdateType.RELATIONSHIP_DORMANT,
                    person_id=other_id,
                    occurred_at=profile.last_meaningful_interaction_at,
                    label=f"{person.display_name}さんとの関係に変化がありました",
                )
                candidates.append((profile.last_meaningful_interaction_at, _enrich(item, person)))

        # One line per person: a reunion says more than the meeting that caused it, and several
        # meetings with the same person are one line, dated by the latest.
        best: dict[UUID, tuple[datetime, EnrichedNetworkUpdate]] = {}
        for when, enriched in candidates:
            who = enriched.item.person_id
            held = best.get(who)
            if held is None or _rank(when, enriched) > _rank(*held):
                best[who] = (when, enriched)
        ordered = sorted(best.values(), key=lambda x: x[0], reverse=True)
        updates = tuple(enriched for _, enriched in ordered[:_MAX_UPDATES])

        # Insight
        active_count = sum(1 for p in profiles if p.state in _ACTIVE_STATES)
        dormant_count = sum(1 for p in profiles if p.state == RelationshipState.DORMANT)
        insight = _build_insight(active_count, dormant_count)

        return updates, insight


def _rank(when: datetime, enriched: EnrichedNetworkUpdate) -> tuple[bool, datetime]:
    return (enriched.item.type is NetworkUpdateType.RELATIONSHIP_RECONNECTED, when)


def _enrich(item: NetworkUpdateItem, person: Person) -> EnrichedNetworkUpdate:
    return EnrichedNetworkUpdate(
        item=item,
        display_name=person.display_name,
        role=person.role,
        avatar_url=person.avatar_url,
    )


def _other_participant(event: InteractionEvent, person_id: UUID) -> UUID | None:
    others = [p for p in event.participant_ids if p != person_id]
    return others[0] if len(others) == 1 else None


def _build_insight(active_count: int, dormant_count: int) -> NetworkInsight:
    if active_count > 0:
        text = f"現在、{active_count}人と活発につながっています"
    elif dormant_count > 3:
        text = f"休眠中のつながりが{dormant_count}件あります。RECONNECT 推薦を参考にしてみましょう"
    else:
        text = "ネットワークを記録して、より良い提案を受けましょう"
    return NetworkInsight(text=text, active_count=active_count, dormant_count=dormant_count)
