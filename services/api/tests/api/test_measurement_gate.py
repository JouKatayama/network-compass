"""ADR-019: the comparison group is shown no recommendations, and a contact is noted, for registered
participants only. Nothing changes for anyone else, or while the key or the share is unset."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import cast
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from network_compass_synthetic.generator import generate_dataset
from network_compass_synthetic.models import SyntheticDataset
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.application.effect_measurement import EffectMeasurement
from app.application.persistence import DemoResetService
from app.domain.effect_measurement import WINDOW_DAYS, Arm, Cohort, Window, pseudonym
from app.domain.entities import Person
from app.domain.enums import HireType
from app.domain.facts import CanonicalFactSet
from app.domain.value_objects import ExternalIdentifier
from app.infrastructure.database import Base, create_session_factory
from app.infrastructure.persistence import (
    SqlAlchemyFactRepository,
    SqlAlchemyRelationshipProfileRepository,
)
from app.infrastructure.persistence.ira import SqlAlchemyIraStore
from app.main import create_app
from app.settings import ApiEnvironment, ApiSettings

KEY = "k" * 40
PERSONA = {"X-Network-Compass-Persona": "P001"}


@dataclass(frozen=True, slots=True)
class World:
    client: TestClient
    dataset: SyntheticDataset
    factory: sessionmaker[Session]
    me: UUID
    other: UUID

    def register(self, hire: HireType = HireType.EXPERIENCED) -> None:
        with self.factory() as session:
            EffectMeasurement(
                SqlAlchemyIraStore(session), key=KEY.encode(), holdout_per_mille=0
            ).register(self.me, hire, datetime.now(UTC))
            session.commit()

    def window(self) -> Window | None:
        with self.factory() as session:
            return SqlAlchemyIraStore(session).window(pseudonym(KEY.encode(), self.me))

    def recommendations(self) -> list[object]:
        response = self.client.get("/api/v1/me/recommendations", headers=PERSONA)
        assert response.status_code == 200
        assert set(response.json()) == {"items"}
        return cast(list[object], response.json()["items"])

    def contact(self) -> int:
        payload = {
            "clientRequestId": str(uuid4()),
            "otherPersonId": str(self.other),
            "type": "COFFEE",
            "durationBucket": "MEDIUM",
            "occurredAt": (datetime.now(UTC) - timedelta(minutes=1)).isoformat(),
        }
        return self.client.post("/api/v1/interactions", json=payload, headers=PERSONA).status_code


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


def _id(dataset: SyntheticDataset, code: str) -> UUID:
    person = next(
        p
        for p in dataset.people
        if ExternalIdentifier("synthetic", code) in cast(Person, p).external_identifiers
    )
    return cast(UUID, person.id)


def _world(settings: ApiSettings) -> Iterator[World]:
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
    app = create_app(settings=settings, session_factory=factory)
    with TestClient(app) as client:
        yield World(client, dataset, factory, _id(dataset, "P001"), _id(dataset, "P018"))
    Base.metadata.drop_all(engine)
    engine.dispose()


def _settings(per_mille: int | None, key: str = KEY) -> ApiSettings:
    return ApiSettings(
        environment=ApiEnvironment.TEST,
        development_persona="P001",
        ira_key=key,
        ira_holdout_per_mille=per_mille,
    )


@pytest.fixture
def everyone_compared() -> Iterator[World]:
    yield from _world(_settings(1000))


@pytest.fixture
def everyone_recommended() -> Iterator[World]:
    yield from _world(_settings(0))


@pytest.fixture
def switched_off() -> Iterator[World]:
    yield from _world(_settings(None))


@pytest.fixture
def no_key() -> Iterator[World]:
    yield from _world(_settings(1000, key=""))


def test_the_comparison_group_is_shown_nothing_and_says_nothing_about_why(
    everyone_compared: World,
) -> None:
    everyone_compared.register()
    assert everyone_compared.recommendations() == []
    window = everyone_compared.window()
    assert window is not None and window.arm is Arm.HOLDOUT and not window.recommended


def test_the_recommended_group_sees_them_and_the_window_notes_only_that_they_were_shown(
    everyone_recommended: World,
) -> None:
    everyone_recommended.register()
    assert everyone_recommended.recommendations()
    window = everyone_recommended.window()
    assert window is not None and window.arm is Arm.RECOMMENDED
    assert window.recommended and not window.contacted


@pytest.mark.parametrize("world", ["everyone_compared", "everyone_recommended"])
def test_someone_who_did_not_agree_sees_them_as_ever_and_leaves_no_trace(
    world: str, request: pytest.FixtureRequest
) -> None:
    w: World = request.getfixturevalue(world)
    assert w.recommendations()
    assert w.contact() == 201
    assert w.window() is None


@pytest.mark.parametrize("world", ["switched_off", "no_key"])
def test_with_no_share_or_no_key_nothing_changes_even_for_a_registered_person(
    world: str, request: pytest.FixtureRequest, caplog: pytest.LogCaptureFixture
) -> None:
    w: World = request.getfixturevalue(world)
    with w.factory() as session:
        EffectMeasurement(
            SqlAlchemyIraStore(session), key=KEY.encode(), holdout_per_mille=0
        ).register(w.me, HireType.EXPERIENCED, datetime.now(UTC))
        session.commit()
    assert w.recommendations()
    assert w.contact() == 201
    assert w.window() is None
    assert not [r for r in caplog.records if r.name == "app.measurement_gate"]


def test_a_person_outside_the_two_cohorts_cannot_be_registered_so_nothing_happens(
    everyone_compared: World,
) -> None:
    everyone_compared.register(HireType.OTHER)
    assert everyone_compared.recommendations()
    assert everyone_compared.window() is None


@pytest.mark.parametrize("world", ["everyone_compared", "everyone_recommended"])
def test_a_contact_is_noted_in_the_open_window_for_either_group(
    world: str, request: pytest.FixtureRequest
) -> None:
    w: World = request.getfixturevalue(world)
    w.register()
    w.recommendations()
    assert w.contact() == 201
    window = w.window()
    assert window is not None and window.contacted


def test_a_contact_before_any_window_exists_does_not_open_one(
    everyone_recommended: World,
) -> None:
    everyone_recommended.register()
    assert everyone_recommended.contact() == 201
    assert everyone_recommended.window() is None


def test_a_closed_window_becomes_a_count_and_the_person_is_no_longer_in_it(
    everyone_recommended: World,
) -> None:
    w = everyone_recommended
    w.register()
    w.recommendations()
    w.contact()
    later: Callable[[], date] = lambda: datetime.now(UTC).date() + timedelta(days=WINDOW_DAYS + 1)  # noqa: E731
    with w.factory() as session:
        service = EffectMeasurement(
            SqlAlchemyIraStore(session), key=KEY.encode(), holdout_per_mille=0
        )
        assert service.close_due(later()) == 1
        session.commit()
    assert w.window() is None
    with w.factory() as session:
        cells = SqlAlchemyIraStore(session).counters()
    assert {(k.arm, k.cohort): (c.persons, c.contacted) for k, c in cells.items()} == {
        (Arm.RECOMMENDED, Cohort.EXPERIENCED): (1, 1)
    }


def test_a_window_past_its_end_withholds_nothing_until_the_operator_closes_it(
    everyone_compared: World,
) -> None:
    w = everyone_compared
    w.register()
    assert w.recommendations() == []
    opened = datetime.now(UTC).date() - timedelta(days=WINDOW_DAYS + 6)
    with w.factory() as session:
        store = SqlAlchemyIraStore(session)
        old = store.window(pseudonym(KEY.encode(), w.me))
        assert old is not None
        store.put_window(Window(old.person, old.arm, old.cohort, opened))
        session.commit()
    assert w.recommendations()
    kept = w.window()
    assert kept is not None and kept.opened_on == opened and not kept.recommended
    assert w.contact() == 201
    kept = w.window()
    assert kept is not None and not kept.contacted
    with w.factory() as session:
        service = EffectMeasurement(
            SqlAlchemyIraStore(session), key=KEY.encode(), holdout_per_mille=1000
        )
        assert service.close_due(datetime.now(UTC).date()) == 1
        session.commit()
    assert w.recommendations() == []
    fresh = w.window()
    assert fresh is not None and fresh.opened_on == datetime.now(UTC).date()


def test_a_failure_in_the_measurement_never_stops_the_request(
    everyone_compared: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    everyone_compared.register()

    def boom(*_: object, **__: object) -> None:
        raise RuntimeError("storage unavailable")

    monkeypatch.setattr(SqlAlchemyIraStore, "window", boom)
    assert everyone_compared.recommendations()
    assert everyone_compared.contact() == 201
