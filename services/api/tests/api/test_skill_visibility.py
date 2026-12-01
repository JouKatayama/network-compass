"""A skill someone kept private is not used for anyone else: not shown, not searched, not matched.

Skills start private. Only the owner always sees their own; other people see and search only what
the owner made public.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any, cast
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
from app.domain.facts import CanonicalFactSet
from app.domain.value_objects import ExternalIdentifier
from app.infrastructure.database import Base, create_session_factory
from app.infrastructure.persistence import (
    SqlAlchemyFactRepository,
    SqlAlchemyRelationshipProfileRepository,
)
from app.infrastructure.persistence.models import PersonSkillRecord
from app.main import create_app
from app.settings import ApiEnvironment, ApiSettings

ME = {"X-Network-Compass-Persona": "P001"}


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

    def make_everyone_private(self) -> None:
        with self.factory() as session, session.begin():
            session.execute(update(PersonSkillRecord).values(is_public=False))

    def set_public(self, person_id: UUID, skill_id: UUID, *, public: bool) -> None:
        with self.factory() as session, session.begin():
            session.execute(
                update(PersonSkillRecord)
                .where(
                    PersonSkillRecord.person_id == person_id,
                    PersonSkillRecord.skill_id == skill_id,
                )
                .values(is_public=public)
            )

    def declare(self, person_id: UUID, skill_id: UUID, *, public: bool) -> None:
        with self.factory() as session, session.begin():
            row = session.get(PersonSkillRecord, (person_id, skill_id))
            if row is None:
                other = session.execute(select(PersonSkillRecord)).scalars().first()
                assert other is not None
                session.add(
                    PersonSkillRecord(
                        person_id=person_id,
                        skill_id=skill_id,
                        declared_at=other.declared_at,
                        is_public=public,
                    )
                )
            else:
                row.is_public = public

    def get(self, path: str, **params: Any) -> Any:
        response = self.client.get(f"/api/v1{path}", headers=ME, params=params)
        assert response.status_code == 200, response.text
        return response.json()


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


def a_skill_someone_else_has(world: World) -> tuple[UUID, UUID]:
    me = world.person_id("P001")
    with world.factory() as session:
        row = next(
            r for r in session.execute(select(PersonSkillRecord)).scalars() if r.person_id != me
        )
        return row.person_id, row.skill_id


def test_the_demo_data_keeps_some_skills_public_and_some_private(world: World) -> None:
    with world.factory() as session:
        flags = {r.is_public for r in session.execute(select(PersonSkillRecord)).scalars()}
    assert flags == {True, False}


def test_a_private_skill_is_not_named_on_anyones_recommendation(world: World) -> None:
    world.make_everyone_private()
    for path in ("/me/recommendations", "/me/recommendations?type=investment"):
        items = world.get(path)["items"]
        for item in items:
            assert item["person"].get("skillNames", []) == []


def test_nobody_is_suggested_for_investment_on_skills_they_keep_private(world: World) -> None:
    world.make_everyone_private()
    assert world.get("/me/recommendations", type="investment")["items"] == []


def test_a_public_skill_is_named_and_makes_the_person_a_candidate(world: World) -> None:
    world.make_everyone_private()
    investable = world.get("/me/recommendations", type="investment")["items"]
    assert investable == []
    # Make every other person's skills public again: candidates come back, with their skills.
    me = world.person_id("P001")
    with world.factory() as session, session.begin():
        session.execute(
            update(PersonSkillRecord)
            .where(PersonSkillRecord.person_id != me)
            .values(is_public=True)
        )
    again = world.get("/me/recommendations", type="investment")["items"]
    assert again
    assert all(item["person"]["skillNames"] for item in again)


def test_the_skill_filter_finds_only_people_who_made_that_skill_public(world: World) -> None:
    owner, skill = a_skill_someone_else_has(world)
    world.make_everyone_private()
    hidden = world.get("/people/search", skillId=str(skill), limit=50)["items"]
    assert str(owner) not in {i["person"]["personId"] for i in hidden}
    world.set_public(owner, skill, public=True)
    shown = world.get("/people/search", skillId=str(skill), limit=50)["items"]
    assert str(owner) in {i["person"]["personId"] for i in shown}


def test_a_shared_skill_is_listed_in_common_only_when_the_other_person_made_it_public(
    world: World,
) -> None:
    other, skill = a_skill_someone_else_has(world)
    me = world.person_id("P001")
    world.make_everyone_private()
    world.declare(me, skill, public=False)  # my own private skill still counts for me
    private = world.get(f"/people/{other}")["commonContext"]["skills"]
    assert str(skill) not in {s["id"] for s in private}
    world.set_public(other, skill, public=True)
    public = world.get(f"/people/{other}")["commonContext"]["skills"]
    assert str(skill) in {s["id"] for s in public}


def test_business_networking_lists_only_people_who_made_the_skill_public(world: World) -> None:
    owner, skill = a_skill_someone_else_has(world)
    world.make_everyone_private()
    body = world.get("/me/business-networking-candidates", skill_id=str(skill))
    assert body["direct"] == body["intro"] == body["nurture"] == []
    world.set_public(owner, skill, public=True)
    body = world.get("/me/business-networking-candidates", skill_id=str(skill))
    everyone = body["direct"] + body["intro"] + body["nurture"]
    assert str(owner) in {p["personId"] for p in everyone}


def test_business_networking_names_only_public_skills_of_the_people_it_lists(world: World) -> None:
    owner, skill = a_skill_someone_else_has(world)
    world.make_everyone_private()
    world.set_public(owner, skill, public=True)
    other_skill = next(
        s.id
        for s in world.dataset.skills
        if s.id != skill and s.name  # another skill to hide
    )
    world.declare(owner, other_skill, public=False)
    body = world.get("/me/business-networking-candidates", skill_id=str(skill))
    mine = next(
        p for p in body["direct"] + body["intro"] + body["nurture"] if p["personId"] == str(owner)
    )
    hidden_name = next(s.name for s in world.dataset.skills if s.id == other_skill)
    assert hidden_name not in mine["skillNames"]
