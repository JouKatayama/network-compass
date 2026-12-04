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
from app.domain.enums import RelationshipState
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
class RecommendationApiFixture:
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
def rec_api() -> Iterator[RecommendationApiFixture]:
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
        yield RecommendationApiFixture(client, dataset, factory)
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_recommendations_returns_up_to_three_reconnect_items(
    rec_api: RecommendationApiFixture,
) -> None:
    p001 = _person(rec_api.dataset, "P001")
    response = rec_api.client.get(
        "/api/v1/me/recommendations",
        headers={"X-Network-Compass-Persona": "P001"},
    )
    assert response.status_code == 200
    body = response.json()
    assert set(body.keys()) == {"items"}
    items = body["items"]
    assert isinstance(items, list)
    # 合計は RECONNECT(≤3) + DISCOVER(≤3) で最大 6 件
    assert 0 < len(items) <= 6

    reconnect_items = [i for i in items if i["category"] == "RECONNECT"]
    assert 0 < len(reconnect_items) <= 3

    for item in reconnect_items:
        assert item["reasonCode"] in {
            "STRONG_PAST_RELATIONSHIP",
            "BECOMING_DORMANT",
        }
        assert isinstance(item["reasonText"], str) and len(item["reasonText"]) > 0
        person = item["person"]
        assert isinstance(person["personId"], str)
        assert isinstance(person["displayName"], str)
        assert person["personId"] != str(p001.id)
        assert "activation" not in str(item).lower()
        assert "score" not in str(item).lower()
        # historicalDepth is intentionally exposed for RECONNECT (NC-032 badge)


def test_recommendations_schema_fields_complete(
    rec_api: RecommendationApiFixture,
) -> None:
    response = rec_api.client.get(
        "/api/v1/me/recommendations",
        headers={"X-Network-Compass-Persona": "P001"},
    )
    assert response.status_code == 200
    items = response.json()["items"]
    assert items, "expected at least one recommendation for P001 with demo data"
    item = items[0]
    assert {"person", "category", "reasonCode", "reasonText"} <= set(item.keys())
    person = item["person"]
    assert {"personId", "displayName"} <= set(person.keys())


def test_recommendations_excludes_active_and_close_relationships(
    rec_api: RecommendationApiFixture,
) -> None:
    with rec_api.session_factory() as session:
        profiles = SqlAlchemyRelationshipProfileRepository(session)
        all_profiles = profiles.list_all()

    p001 = _person(rec_api.dataset, "P001")
    active_or_close_ids = {
        (
            profile.pair.person_b_id
            if profile.pair.person_a_id == p001.id
            else profile.pair.person_a_id
        )
        for profile in all_profiles
        if profile.pair.person_a_id == p001.id or profile.pair.person_b_id == p001.id
        if profile.state in (RelationshipState.ACTIVE, RelationshipState.CLOSE)
    }

    response = rec_api.client.get(
        "/api/v1/me/recommendations",
        headers={"X-Network-Compass-Persona": "P001"},
    )
    assert response.status_code == 200
    rec_person_ids = {item["person"]["personId"] for item in response.json()["items"]}
    assert not rec_person_ids & {str(pid) for pid in active_or_close_ids}


def test_recommendations_with_unknown_persona_returns_401(
    rec_api: RecommendationApiFixture,
) -> None:
    response = rec_api.client.get(
        "/api/v1/me/recommendations",
        headers={"X-Network-Compass-Persona": "UNKNOWN_PERSONA_XYZ"},
    )
    assert response.status_code == 401


def test_recommendations_response_contains_no_numeric_scores(
    rec_api: RecommendationApiFixture,
) -> None:
    import json

    response = rec_api.client.get(
        "/api/v1/me/recommendations",
        headers={"X-Network-Compass-Persona": "P001"},
    )
    assert response.status_code == 200
    serialized = json.dumps(response.json())
    for hidden_field in (
        "currentActivation",
        "relationshipStrength",
        "dataConfidence",
        "dormancyRatio",
    ):
        assert hidden_field not in serialized, (
            f"hidden field {hidden_field!r} must not appear in API response"
        )
    # historicalDepth appears only in RECONNECT items per NC-032 (depth badge)


def test_recommendations_includes_discover_items(
    rec_api: RecommendationApiFixture,
) -> None:
    response = rec_api.client.get(
        "/api/v1/me/recommendations",
        headers={"X-Network-Compass-Persona": "P001"},
    )
    assert response.status_code == 200
    items = response.json()["items"]
    discover_items = [item for item in items if item["category"] == "DISCOVER"]
    assert len(discover_items) >= 1, "P001 with demo data should have at least 1 DISCOVER item"
    valid_reason_codes = {
        "MUTUAL_CONNECTION",
        "COMMON_ACTIVITY",
        "COMMON_COMMUNITY",
        "ORG_PROXIMITY",
    }
    for item in discover_items:
        assert item["reasonCode"] in valid_reason_codes
        assert isinstance(item["reasonText"], str) and len(item["reasonText"]) > 0
        assert isinstance(item["person"]["personId"], str)
        assert isinstance(item["person"]["displayName"], str)


def test_recommendations_discover_excludes_known_relationships(
    rec_api: RecommendationApiFixture,
) -> None:
    with rec_api.session_factory() as session:
        profiles = SqlAlchemyRelationshipProfileRepository(session)
        all_profiles = profiles.list_all()

    p001 = _person(rec_api.dataset, "P001")
    known_ids = {
        (
            profile.pair.person_b_id
            if profile.pair.person_a_id == p001.id
            else profile.pair.person_a_id
        )
        for profile in all_profiles
        if profile.pair.person_a_id == p001.id or profile.pair.person_b_id == p001.id
        if profile.state in (RelationshipState.ACTIVE, RelationshipState.CLOSE)
    }

    response = rec_api.client.get(
        "/api/v1/me/recommendations",
        headers={"X-Network-Compass-Persona": "P001"},
    )
    assert response.status_code == 200
    discover_person_ids = {
        item["person"]["personId"]
        for item in response.json()["items"]
        if item["category"] == "DISCOVER"
    }
    assert not discover_person_ids & {str(pid) for pid in known_ids}


def test_recommendations_discover_contains_no_numeric_scores(
    rec_api: RecommendationApiFixture,
) -> None:
    import json

    response = rec_api.client.get(
        "/api/v1/me/recommendations",
        headers={"X-Network-Compass-Persona": "P001"},
    )
    assert response.status_code == 200
    discover_items = [item for item in response.json()["items"] if item["category"] == "DISCOVER"]
    serialized = json.dumps(discover_items)
    for hidden_field in (
        "historicalDepth",
        "currentActivation",
        "discoverScore",
        "dataConfidence",
        "dormancyRatio",
    ):
        assert hidden_field not in serialized, (
            f"hidden field {hidden_field!r} must not appear in DISCOVER items"
        )


# ---- how many are shown (D6): a per-kind limit, and INVESTMENT answers to feedback too ----

HEADERS = {"X-Network-Compass-Persona": "P001"}


def _items(rec_api: RecommendationApiFixture, query: str = "") -> list[dict[str, object]]:
    response = rec_api.client.get(f"/api/v1/me/recommendations{query}", headers=HEADERS)
    assert response.status_code == 200
    items: list[dict[str, object]] = response.json()["items"]
    return items


def _count(items: list[dict[str, object]], category: str) -> int:
    return sum(1 for i in items if i["category"] == category)


def test_the_default_is_still_three_per_kind(rec_api: RecommendationApiFixture) -> None:
    default = _items(rec_api)
    assert _count(default, "RECONNECT") <= 3 and _count(default, "DISCOVER") <= 3
    assert default == _items(rec_api, "?limit=3")


def test_a_limit_applies_to_each_kind_separately(rec_api: RecommendationApiFixture) -> None:
    one = _items(rec_api, "?limit=1")
    assert _count(one, "RECONNECT") == 1 and _count(one, "DISCOVER") == 1
    six = _items(rec_api, "?limit=6")
    assert _count(six, "RECONNECT") >= _count(_items(rec_api), "RECONNECT")
    assert _count(six, "RECONNECT") <= 6 and _count(six, "DISCOVER") <= 6


def test_a_larger_limit_adds_people_without_changing_who_comes_first(
    rec_api: RecommendationApiFixture,
) -> None:
    def ids(items: list[dict[str, object]], category: str) -> list[object]:
        return [i["person"]["personId"] for i in items if i["category"] == category]  # type: ignore[index]

    small, large = _items(rec_api, "?limit=2"), _items(rec_api, "?limit=6")
    for category in ("RECONNECT", "DISCOVER"):
        assert ids(large, category)[: len(ids(small, category))] == ids(small, category)


@pytest.mark.parametrize("bad", ["0", "7", "-1", "abc", ""])
def test_a_limit_outside_one_to_six_is_refused(rec_api: RecommendationApiFixture, bad: str) -> None:
    response = rec_api.client.get(f"/api/v1/me/recommendations?limit={bad}", headers=HEADERS)
    assert response.status_code == 422


def test_the_limit_also_applies_to_investment(rec_api: RecommendationApiFixture) -> None:
    for limit in (1, 2):
        items = _items(rec_api, f"?type=investment&limit={limit}")
        assert len(items) <= limit
        assert all(i["category"] == "INVESTMENT" for i in items)


def test_a_person_set_aside_is_not_offered_again_as_investment(
    rec_api: RecommendationApiFixture,
) -> None:
    before = _items(rec_api, "?type=investment&limit=6")
    assert before, "P001 with demo data should have an investment candidate"
    first = before[0]
    response = rec_api.client.post(
        "/api/v1/me/recommendations/feedback",
        headers=HEADERS,
        json={
            "subjectPersonId": first["person"]["personId"],  # type: ignore[index]
            "category": "INVESTMENT",
            "reasonCode": first["reasonCode"],
            "feedbackType": "DISMISSED",
            "clientRequestId": "studio-test-0001",
        },
    )
    assert response.status_code == 201
    after = _items(rec_api, "?type=investment&limit=6")
    assert first["person"]["personId"] not in [  # type: ignore[index]
        i["person"]["personId"]  # type: ignore[index]
        for i in after
    ]
    assert len(after) <= len(before)
