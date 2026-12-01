"""Profile views are recorded and shown only when both people agreed. It is off for everyone.

Agreeing is opt-in. Stopping erases every view the person made or received.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any, cast
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from network_compass_synthetic.generator import generate_dataset
from network_compass_synthetic.models import SyntheticDataset
from sqlalchemy import Engine, create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.application.persistence import DemoResetService
from app.domain.entities import Person
from app.domain.facts import CanonicalFactSet
from app.domain.value_objects import ExternalIdentifier
from app.infrastructure.database import Base, create_session_factory
from app.infrastructure.persistence import (
    SqlAlchemyFactRepository,
    SqlAlchemyRelationshipProfileRepository,
)
from app.infrastructure.persistence.models import ProfileViewRecord
from app.main import create_app
from app.settings import ApiEnvironment, ApiSettings


@dataclass(frozen=True, slots=True)
class World:
    client: TestClient
    factory: sessionmaker[Session]
    dataset: SyntheticDataset

    def person_id(self, code: str) -> UUID:
        person = next(
            p
            for p in self.dataset.people
            if ExternalIdentifier("synthetic", code) in cast(Person, p).external_identifiers
        )
        return cast(UUID, person.id)

    def call(self, who: str, method: str, path: str, **kwargs: Any) -> Any:
        response = self.client.request(
            method,
            f"/api/v1{path}",
            headers={"X-Network-Compass-Persona": who},
            **kwargs,
        )
        assert response.status_code < 400, response.text
        return response.json()

    def agree(self, who: str, enabled: bool = True) -> None:
        self.call(who, "PUT", "/me/profile-view-sharing", json={"enabled": enabled})

    def look_at(self, who: str, other: str) -> None:
        self.call(who, "GET", f"/people/{self.person_id(other)}")

    def viewers_seen_by(self, who: str) -> list[str]:
        body = self.call(who, "GET", "/me/profile-views")
        return [v["viewer"]["personId"] for v in body["viewers"]]

    def stored_views(self) -> int:
        with self.factory() as session:
            return int(session.scalar(select(func.count()).select_from(ProfileViewRecord)) or 0)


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
    app = create_app(
        settings=ApiSettings(environment=ApiEnvironment.TEST, development_persona="P001"),
        session_factory=factory,
    )
    with TestClient(app) as client:
        yield World(client, factory, dataset)
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_it_is_off_for_everyone_until_they_say_yes(world: World) -> None:
    assert world.call("P001", "GET", "/me/profile-view-sharing") == {"enabled": False}
    world.look_at("P001", "P018")
    assert world.stored_views() == 0
    body = world.call("P018", "GET", "/me/profile-views")
    assert body["viewers"] == [] and body["sharingEnabled"] is False


@pytest.mark.parametrize("agreeing", ["P001", "P018"])
def test_one_person_agreeing_is_not_enough(world: World, agreeing: str) -> None:
    world.agree(agreeing)
    world.look_at("P001", "P018")
    assert world.stored_views() == 0
    assert world.viewers_seen_by("P018") == []


def test_when_both_agreed_the_viewed_person_sees_who_looked_and_the_viewer_sees_nothing(
    world: World,
) -> None:
    world.agree("P001")
    world.agree("P018")
    world.look_at("P001", "P018")
    assert world.viewers_seen_by("P018") == [str(world.person_id("P001"))]
    assert world.call("P018", "GET", "/me/profile-views")["sharingEnabled"] is True
    assert world.viewers_seen_by("P001") == []


def test_stopping_erases_what_the_person_saw_and_what_they_left_behind(world: World) -> None:
    world.agree("P001")
    world.agree("P018")
    world.look_at("P001", "P018")
    world.look_at("P018", "P001")
    assert world.stored_views() == 2
    world.agree("P001", enabled=False)
    assert world.stored_views() == 0
    assert world.viewers_seen_by("P018") == []
    assert world.call("P001", "GET", "/me/profile-views")["sharingEnabled"] is False
    world.look_at("P018", "P001")
    assert world.stored_views() == 0


def test_stopping_by_the_viewed_person_hides_what_others_left_on_them(world: World) -> None:
    world.agree("P001")
    world.agree("P018")
    world.look_at("P001", "P018")
    world.agree("P018", enabled=False)
    assert world.stored_views() == 0


def test_agreeing_twice_changes_nothing_and_an_unknown_field_is_refused(world: World) -> None:
    world.agree("P001")
    world.agree("P001")
    assert world.call("P001", "GET", "/me/profile-view-sharing") == {"enabled": True}
    response = world.client.put(
        "/api/v1/me/profile-view-sharing",
        headers={"X-Network-Compass-Persona": "P001"},
        json={"enabled": True, "for": "someone"},
    )
    assert response.status_code == 422


def test_a_viewer_who_agreed_but_not_the_viewed_person_leaves_no_trace_of_either(
    world: World,
) -> None:
    world.agree("P001")
    world.look_at("P001", "P018")
    world.agree("P018")
    assert world.viewers_seen_by("P018") == []
    assert world.stored_views() == 0
