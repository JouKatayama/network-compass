from datetime import UTC, date, datetime, timedelta
from uuid import UUID

import pytest

from app.domain.entities import Person
from app.domain.enums import HireType
from app.domain.ramp_engine import NetworkRampPhase, RampEngine

REFERENCE_DATE = date(2026, 8, 10)
JOINED_AT_BASE = datetime(2026, 1, 1, tzinfo=UTC)

ORG_A = UUID(int=100)
ORG_B = UUID(int=101)
COM_A = UUID(int=200)
COM_B = UUID(int=201)


def _person(
    idx: int,
    *,
    hire_type: HireType = HireType.GRADUATE,
    days_since_join: int = 30,
    org_id: UUID | None = ORG_A,
) -> Person:
    joined_at = datetime.combine(
        REFERENCE_DATE - timedelta(days=days_since_join),
        datetime.min.time(),
        tzinfo=UTC,
    )
    return Person(
        id=UUID(int=idx),
        display_name=f"Person {idx}",
        joined_at=joined_at,
        hire_type=hire_type,
        primary_organization_unit_id=org_id,
    )


@pytest.fixture
def engine() -> RampEngine:
    return RampEngine()


# --- Graduate phase tests ---


def test_graduate_belong_phase(engine: RampEngine) -> None:
    person = _person(1, hire_type=HireType.GRADUATE, days_since_join=15)
    phase = engine.determine_phase(person, 0, reference_date=REFERENCE_DATE)
    assert phase == NetworkRampPhase.BELONG


def test_graduate_learn_connect_phase(engine: RampEngine) -> None:
    person = _person(1, hire_type=HireType.GRADUATE, days_since_join=45)
    phase = engine.determine_phase(person, 3, reference_date=REFERENCE_DATE)
    assert phase == NetworkRampPhase.LEARN_CONNECT


def test_graduate_expand_phase_by_days(engine: RampEngine) -> None:
    person = _person(1, hire_type=HireType.GRADUATE, days_since_join=100)
    phase = engine.determine_phase(person, 3, reference_date=REFERENCE_DATE)
    assert phase == NetworkRampPhase.EXPAND


def test_graduate_expand_phase_by_relationships(engine: RampEngine) -> None:
    person = _person(1, hire_type=HireType.GRADUATE, days_since_join=60)
    phase = engine.determine_phase(person, 7, reference_date=REFERENCE_DATE)
    assert phase == NetworkRampPhase.EXPAND


def test_graduate_activate_phase(engine: RampEngine) -> None:
    person = _person(1, hire_type=HireType.GRADUATE, days_since_join=200)
    phase = engine.determine_phase(person, 8, reference_date=REFERENCE_DATE)
    assert phase == NetworkRampPhase.ACTIVATE


# --- Experienced phase tests ---


def test_experienced_land_connect_phase(engine: RampEngine) -> None:
    person = _person(1, hire_type=HireType.EXPERIENCED, days_since_join=20)
    phase = engine.determine_phase(person, 0, reference_date=REFERENCE_DATE)
    assert phase == NetworkRampPhase.LAND_CONNECT


def test_experienced_expand_phase(engine: RampEngine) -> None:
    person = _person(1, hire_type=HireType.EXPERIENCED, days_since_join=50)
    phase = engine.determine_phase(person, 0, reference_date=REFERENCE_DATE)
    assert phase == NetworkRampPhase.EXPAND


def test_experienced_activate_phase(engine: RampEngine) -> None:
    person = _person(1, hire_type=HireType.EXPERIENCED, days_since_join=100)
    phase = engine.determine_phase(person, 5, reference_date=REFERENCE_DATE)
    assert phase == NetworkRampPhase.ACTIVATE


# --- Not eligible ---


def test_not_eligible_other_hire_type(engine: RampEngine) -> None:
    person = _person(1, hire_type=HireType.OTHER, days_since_join=30)
    phase = engine.determine_phase(person, 0, reference_date=REFERENCE_DATE)
    assert phase is None


def test_not_eligible_old_joiner(engine: RampEngine) -> None:
    person = _person(1, hire_type=HireType.GRADUATE, days_since_join=400)
    phase = engine.determine_phase(person, 2, reference_date=REFERENCE_DATE)
    assert phase is None


# --- Scoring tests ---


def test_ramp_score_org_proximity(engine: RampEngine) -> None:
    current = _person(1, org_id=ORG_A)
    same_org = _person(2, org_id=ORG_A)
    diff_org = _person(3, org_id=ORG_B)

    results = engine.score_ramp_candidates(
        current,
        [same_org, diff_org],
        communities_by_person={},
        active_close_counts={},
    )
    # same_org candidate should be ranked first
    assert results[0].person_id == same_org.id
    assert "ORG_PROXIMITY" in results[0].reason_codes
    assert results[0].score >= 3


def test_ramp_score_popular_connector(engine: RampEngine) -> None:
    current = _person(1, org_id=ORG_A)
    popular = _person(2, org_id=ORG_B)
    ordinary = _person(3, org_id=ORG_B)

    results = engine.score_ramp_candidates(
        current,
        [ordinary, popular],
        communities_by_person={},
        active_close_counts={popular.id: 7, ordinary.id: 2},
    )
    popular_result = next(r for r in results if r.person_id == popular.id)
    assert "MUTUAL_CONNECTION" in popular_result.reason_codes
    assert popular_result.score >= 1
    assert results[0].person_id == popular.id
