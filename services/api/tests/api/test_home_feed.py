import json
from collections.abc import Iterator
from dataclasses import dataclass
from typing import cast

import pytest
from fastapi.testclient import TestClient
from network_compass_synthetic.generator import generate_dataset
from network_compass_synthetic.models import SyntheticDataset
from sqlalchemy import Engine, create_engine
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
from app.main import create_app
from app.settings import ApiEnvironment, ApiSettings


@dataclass(frozen=True, slots=True)
class HomeFeedApiFixture:
    client: TestClient
    dataset: SyntheticDataset
    session_factory: sessionmaker[Session]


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


def _person(dataset: SyntheticDataset, code: str) -> Person:
    return cast(
        Person,
        next(
            person
            for person in dataset.people
            if ExternalIdentifier("synthetic", code) in person.external_identifiers
        ),
    )


@pytest.fixture
def home_feed_api() -> Iterator[HomeFeedApiFixture]:
    engine: Engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = create_session_factory(engine)
    dataset = generate_dataset("demo")
    with factory() as session, session.begin():
        DemoResetService(
            SqlAlchemyFactRepository(session),
            SqlAlchemyRelationshipProfileRepository(session),
        ).reset(
            _facts(dataset),
            dataset_version=dataset.dataset_version,
            seed=dataset.seed,
            calculated_at=dataset.generated_at,
        )
    app = create_app(
        settings=ApiSettings(environment=ApiEnvironment.TEST),
        session_factory=factory,
    )
    with TestClient(app) as client:
        yield HomeFeedApiFixture(client, dataset, factory)
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_home_feed_returns_200(home_feed_api: HomeFeedApiFixture) -> None:
    response = home_feed_api.client.get(
        "/api/v1/me/home-feed",
        headers={"X-Network-Compass-Persona": "P001"},
    )
    assert response.status_code == 200
    body = response.json()
    assert "networkUpdates" in body
    assert "insight" in body


def test_home_feed_has_insight_text(home_feed_api: HomeFeedApiFixture) -> None:
    response = home_feed_api.client.get(
        "/api/v1/me/home-feed",
        headers={"X-Network-Compass-Persona": "P001"},
    )
    assert response.status_code == 200
    insight = response.json()["insight"]
    assert isinstance(insight["text"], str) and len(insight["text"]) > 0
    assert isinstance(insight["activeCount"], int)
    assert isinstance(insight["dormantCount"], int)
    assert insight["activeCount"] >= 0
    assert insight["dormantCount"] >= 0


def test_home_feed_network_updates_sorted_by_recency(
    home_feed_api: HomeFeedApiFixture,
) -> None:
    response = home_feed_api.client.get(
        "/api/v1/me/home-feed",
        headers={"X-Network-Compass-Persona": "P001"},
    )
    assert response.status_code == 200
    updates = response.json()["networkUpdates"]
    assert isinstance(updates, list)
    assert len(updates) <= 5
    if len(updates) >= 2:
        dates = [item["occurredAt"] for item in updates]
        assert dates == sorted(dates, reverse=True)


def test_home_feed_contains_no_numeric_scores(home_feed_api: HomeFeedApiFixture) -> None:
    response = home_feed_api.client.get(
        "/api/v1/me/home-feed",
        headers={"X-Network-Compass-Persona": "P001"},
    )
    assert response.status_code == 200
    serialized = json.dumps(response.json())
    for hidden_field in (
        "historicalDepth",
        "currentActivation",
        "dormancyRatio",
        "dataConfidence",
        "relationshipStrength",
    ):
        assert hidden_field not in serialized, (
            f"internal field {hidden_field!r} must not appear in home-feed response"
        )


def test_home_feed_unknown_persona_returns_401(home_feed_api: HomeFeedApiFixture) -> None:
    response = home_feed_api.client.get(
        "/api/v1/me/home-feed",
        headers={"X-Network-Compass-Persona": "UNKNOWN_XYZ"},
    )
    assert response.status_code == 401


def test_home_feed_update_person_fields_complete(home_feed_api: HomeFeedApiFixture) -> None:
    response = home_feed_api.client.get(
        "/api/v1/me/home-feed",
        headers={"X-Network-Compass-Persona": "P001"},
    )
    assert response.status_code == 200
    updates = response.json()["networkUpdates"]
    for update in updates:
        assert "person" in update
        assert "personId" in update["person"]
        assert "displayName" in update["person"]
        assert isinstance(update["label"], str) and len(update["label"]) > 0
        assert "type" in update
        assert update["type"] in (
            "INTERACTION_RECORDED",
            "RELATIONSHIP_RECONNECTED",
            "RELATIONSHIP_DORMANT",
        )
