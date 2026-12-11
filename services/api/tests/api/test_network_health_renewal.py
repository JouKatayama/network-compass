"""The renewal count says how many people the member met again lately, not when the numbers were
last recalculated (a recalculation moves that time, the meeting does not)."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from network_compass_synthetic.generator import generate_dataset
from network_compass_synthetic.models import SyntheticDataset
from sqlalchemy import Engine, create_engine, select, update
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.application.persistence import DemoResetService
from app.domain.entities import Person
from app.domain.enums import RelationshipState
from app.domain.facts import CanonicalFactSet
from app.domain.value_objects import ExternalIdentifier
from app.infrastructure.database import Base, create_session_factory
from app.infrastructure.persistence import (
    SqlAlchemyFactRepository,
    SqlAlchemyRelationshipProfileRepository,
)
from app.infrastructure.persistence.models import RelationshipProfileRecord
from app.main import create_app
from app.settings import ApiEnvironment, ApiSettings

ME = {"X-Network-Compass-Persona": "P001"}


@dataclass(frozen=True, slots=True)
class World:
    client: TestClient
    factory: sessionmaker[Session]
    me: UUID

    def renewals(self) -> int:
        response = self.client.get("/api/v1/me/network-health", headers=ME)
        assert response.status_code == 200
        return int(response.json()["renewalCount"])

    def reconnected_pairs(self) -> list[tuple[UUID, UUID]]:
        with self.factory() as session:
            rows = session.execute(
                select(RelationshipProfileRecord).where(
                    RelationshipProfileRecord.state == RelationshipState.RECONNECTED,
                    (RelationshipProfileRecord.person_a_id == self.me)
                    | (RelationshipProfileRecord.person_b_id == self.me),
                )
            ).scalars()
            return [(r.person_a_id, r.person_b_id) for r in rows]

    def date_every_reunion(self, *, met: datetime, recalculated: datetime) -> None:
        with self.factory() as session, session.begin():
            session.execute(
                update(RelationshipProfileRecord)
                .where(RelationshipProfileRecord.state == RelationshipState.RECONNECTED)
                .values(last_meaningful_interaction_at=met, calculated_at=recalculated)
            )


def _facts(dataset: SyntheticDataset) -> CanonicalFactSet:
    return CanonicalFactSet(
        people=dataset.people,
        organization_units=dataset.organization_units,
        communities=dataset.communities,
        community_memberships=dataset.community_memberships,
        activities=dataset.activities,
        person_activities=dataset.person_activities,
        skills=dataset.skills,
        person_skills=dataset.person_skills,
        projects=dataset.projects,
        project_participations=dataset.project_participations,
        interaction_events=dataset.interaction_events,
    )


@pytest.fixture
def world() -> Iterator[World]:
    engine: Engine = create_engine(
        "sqlite+pysqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = create_session_factory(engine)
    dataset = generate_dataset("demo")
    with factory() as session, session.begin():
        DemoResetService(
            SqlAlchemyFactRepository(session), SqlAlchemyRelationshipProfileRepository(session)
        ).reset(
            _facts(dataset),
            dataset_version=dataset.dataset_version,
            seed=dataset.seed,
            calculated_at=dataset.generated_at,
        )
    me = next(
        p.id
        for p in dataset.people
        if ExternalIdentifier("synthetic", "P001") in cast(Person, p).external_identifiers
    )
    app = create_app(
        settings=ApiSettings(environment=ApiEnvironment.TEST, development_persona="P001"),
        session_factory=factory,
    )
    with TestClient(app) as client:
        yield World(client, factory, cast(UUID, me))
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_the_demo_has_a_reunion_to_count(world: World) -> None:
    assert world.reconnected_pairs()


def test_a_reunion_months_ago_is_not_counted_just_because_the_numbers_were_recalculated_today(
    world: World,
) -> None:
    now = datetime.now(UTC)
    world.date_every_reunion(met=now - timedelta(days=200), recalculated=now)
    assert world.renewals() == 0


def test_the_edge_of_the_thirty_days(world: World) -> None:
    # One window for "met again", on the home feed and here (D5: metrics-v1).
    now = datetime.now(UTC)
    pairs = len(world.reconnected_pairs())
    world.date_every_reunion(met=now - timedelta(days=29), recalculated=now)
    assert world.renewals() == pairs
    world.date_every_reunion(met=now - timedelta(days=31), recalculated=now)
    assert world.renewals() == 0


def test_active_leaves_out_people_met_again_and_they_are_counted_apart(world: World) -> None:
    # D5: "active" is ACTIVE and CLOSE; RECONNECTED is the separate "met again" count.
    now = datetime.now(UTC)
    world.date_every_reunion(met=now - timedelta(days=5), recalculated=now)
    with world.factory() as session:
        mine = [
            r
            for r in session.execute(select(RelationshipProfileRecord)).scalars()
            if world.me in (r.person_a_id, r.person_b_id)
        ]
    expected_active = sum(
        1 for r in mine if r.state in (RelationshipState.ACTIVE, RelationshipState.CLOSE)
    )
    expected_met_again = sum(1 for r in mine if r.state == RelationshipState.RECONNECTED)
    assert expected_met_again > 0
    body = world.client.get("/api/v1/me/network-health", headers=ME).json()
    assert body["activeCount"] == expected_active
    assert body["renewalCount"] == expected_met_again
    assert body["activeCount"] + body["renewalCount"] <= body["totalConnections"]


def test_due_to_reconnect_counts_only_lapsed_relationships_the_recommendation_would_offer(
    world: World,
) -> None:
    # The demo's last contacts are all long ago, so only the state and depth decide.
    with world.factory() as session:
        mine = [
            r
            for r in session.execute(select(RelationshipProfileRecord)).scalars()
            if world.me in (r.person_a_id, r.person_b_id)
        ]
    expected = sum(
        1
        for r in mine
        if r.state in (RelationshipState.DORMANT, RelationshipState.WEAK)
        and r.historical_depth >= 0.3
    )
    body = world.client.get("/api/v1/me/network-health", headers=ME).json()
    assert body["reconnectDueCount"] == expected
    assert expected < body["totalConnections"], "active relationships are not 'due'"
