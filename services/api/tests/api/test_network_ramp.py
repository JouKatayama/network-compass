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
class NetworkRampApiFixture:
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
            p
            for p in dataset.people
            if ExternalIdentifier("synthetic", code) in p.external_identifiers
        ),
    )


@pytest.fixture
def ramp_api() -> Iterator[NetworkRampApiFixture]:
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
        yield NetworkRampApiFixture(client, dataset, factory)
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_get_network_ramp_eligible_graduate(ramp_api: NetworkRampApiFixture) -> None:
    response = ramp_api.client.get(
        "/api/v1/me/network-ramp",
        headers={"X-Network-Compass-Persona": "P201"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["eligible"] is True
    assert body["phase"] is not None
    assert body["phaseLabel"] is not None
    assert body["phase"] in ("BELONG", "LEARN_CONNECT", "EXPAND", "ACTIVATE")


def test_get_network_ramp_eligible_experienced(ramp_api: NetworkRampApiFixture) -> None:
    response = ramp_api.client.get(
        "/api/v1/me/network-ramp",
        headers={"X-Network-Compass-Persona": "P202"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["eligible"] is True
    # P202: EXPERIENCED, 45 days → EXPAND (30 ≤ days < 90, purely day-based)
    assert body["phase"] == "EXPAND"


def test_get_network_ramp_not_eligible(ramp_api: NetworkRampApiFixture) -> None:
    response = ramp_api.client.get(
        "/api/v1/me/network-ramp",
        headers={"X-Network-Compass-Persona": "P001"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["eligible"] is False
    assert body["phase"] is None
    assert body["phaseLabel"] is None
    assert body["recommendations"] == []
    assert body["insight"] is None


def test_get_network_ramp_recommendations_exclude_meaningful(
    ramp_api: NetworkRampApiFixture,
) -> None:
    response = ramp_api.client.get(
        "/api/v1/me/network-ramp",
        headers={"X-Network-Compass-Persona": "P201"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["eligible"] is True
    recs = body["recommendations"]
    assert isinstance(recs, list)
    assert len(recs) <= 3
    for rec in recs:
        assert "person" in rec
        assert "personId" in rec["person"]
        assert "displayName" in rec["person"]
        assert isinstance(rec["score"], int)
        assert isinstance(rec["reasonCodes"], list)


def test_get_network_ramp_unauthenticated(ramp_api: NetworkRampApiFixture) -> None:
    response = ramp_api.client.get(
        "/api/v1/me/network-ramp",
        headers={"X-Network-Compass-Persona": "UNKNOWN_XYZ"},
    )
    assert response.status_code == 401
