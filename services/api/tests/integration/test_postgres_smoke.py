"""PostgreSQL integration smoke tests.

These tests require a live PostgreSQL database.
Run with:

    POSTGRES_TEST_URL=postgresql+psycopg://...@localhost:5432/network_compass \\
        pytest tests/integration/ -m integration -v

Or via Docker Compose:

    scripts/test-integration.sh
"""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from network_compass_synthetic.generator import generate_dataset
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.application.persistence import DemoResetService
from app.domain.entities import Person
from app.domain.facts import CanonicalFactSet
from app.domain.value_objects import ExternalIdentifier
from app.infrastructure.database import create_session_factory
from app.infrastructure.persistence import (
    SqlAlchemyFactRepository,
    SqlAlchemyRelationshipProfileRepository,
)
from app.main import create_app
from app.settings import ApiEnvironment, ApiSettings


@dataclass(frozen=True, slots=True)
class _PgFixture:
    client: TestClient
    session_factory: sessionmaker[Session]


def _facts(dataset: object) -> CanonicalFactSet:
    from network_compass_synthetic.models import SyntheticDataset

    ds = cast(SyntheticDataset, dataset)
    return CanonicalFactSet(
        people=ds.people,
        organization_units=ds.organization_units,
        communities=ds.communities,
        community_memberships=ds.community_memberships,
        activities=ds.activities,
        person_activities=ds.person_activities,
        skills=ds.skills,
        person_skills=ds.person_skills,
        projects=ds.projects,
        project_participations=ds.project_participations,
        interaction_events=ds.interaction_events,
    )


def _person(dataset: object, code: str) -> Person:
    from network_compass_synthetic.models import SyntheticDataset

    ds = cast(SyntheticDataset, dataset)
    return cast(
        Person,
        next(
            person
            for person in ds.people
            if ExternalIdentifier("synthetic", code) in person.external_identifiers
        ),
    )


@pytest.fixture(scope="module")
def pg_api(postgres_engine: Engine) -> Iterator[_PgFixture]:
    factory = create_session_factory(postgres_engine)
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
        yield _PgFixture(client, factory)


@pytest.mark.integration
def test_pg_health_returns_ok(pg_api: _PgFixture) -> None:
    response = pg_api.client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.integration
def test_pg_network_returns_graph(pg_api: _PgFixture) -> None:
    response = pg_api.client.get("/api/v1/me/network")
    assert response.status_code == 200
    body = response.json()
    assert "nodes" in body
    assert len(body["nodes"]) > 0


@pytest.mark.integration
def test_pg_people_search_empty_query(pg_api: _PgFixture) -> None:
    response = pg_api.client.get("/api/v1/people/search", params={"q": ""})
    assert response.status_code == 200
    body = response.json()
    assert len(body["items"]) > 0


@pytest.mark.integration
def test_pg_people_search_with_query(pg_api: _PgFixture) -> None:
    response = pg_api.client.get("/api/v1/people/search", params={"q": "Synthetic"})
    assert response.status_code == 200
    body = response.json()
    assert len(body["items"]) > 0


@pytest.mark.integration
def test_pg_capture_interaction(pg_api: _PgFixture) -> None:
    from network_compass_synthetic.models import SyntheticDataset

    dataset = generate_dataset("demo")
    ds = cast(SyntheticDataset, dataset)
    p018 = _person(ds, "P018")
    payload = {
        "clientRequestId": str(uuid4()),
        "otherPersonIds": [str(p018.id)],
        "type": "COFFEE",
        "durationBucket": "MEDIUM",
        "occurredAt": (datetime.now(UTC) - timedelta(minutes=1)).isoformat(),
    }
    response = pg_api.client.post("/api/v1/interactions", json=payload)
    assert response.status_code == 201


@pytest.mark.integration
def test_pg_recommendations_returns_result(pg_api: _PgFixture) -> None:
    response = pg_api.client.get("/api/v1/me/recommendations")
    assert response.status_code == 200
    body = response.json()
    assert "reconnect" in body
    assert "discover" in body


@pytest.mark.integration
def test_pg_home_feed_returns_result(pg_api: _PgFixture) -> None:
    response = pg_api.client.get("/api/v1/me/home-feed")
    assert response.status_code == 200
    body = response.json()
    assert "networkUpdates" in body
    assert "insight" in body


@pytest.mark.integration
def test_pg_network_ramp_returns_result(pg_api: _PgFixture) -> None:
    response = pg_api.client.get("/api/v1/me/network-ramp")
    assert response.status_code == 200
    body = response.json()
    assert "eligible" in body
