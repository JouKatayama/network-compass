"""D5 (metrics-v1): one meaning for "active", "met again" and "due to reconnect"."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest

from app.domain.enums import RelationshipState
from app.domain.metrics_definitions import (
    ACTIVE_STATES,
    DEEPENED_STATES,
    METRICS_VERSION,
    RECONNECT_DUE_DAYS,
    REUNION_WINDOW_DAYS,
    is_active,
    is_reconnect_due,
    is_reunion,
)
from app.domain.relationships import RelationshipProfile
from app.domain.value_objects import PersonPair

NOW = datetime(2026, 12, 11, 9, tzinfo=UTC)
A, B = UUID(int=1), UUID(int=2)


def profile(
    state: RelationshipState, *, days_ago: float = 10, depth: float = 0.5
) -> RelationshipProfile:
    return RelationshipProfile(
        pair=PersonPair.between(A, B),
        current_activation=0.5,
        historical_depth=depth,
        digital_evidence=0.5,
        analog_evidence=0.3,
        social_context=0.2,
        reciprocity=0.5,
        channel_diversity=0.4,
        relationship_strength=0.4,
        state=state,
        first_meaningful_interaction_at=NOW - timedelta(days=400),
        last_meaningful_interaction_at=NOW - timedelta(days=days_ago),
        expected_cadence_days=30.0,
        dormancy_ratio=0.2,
        data_confidence=0.8,
        model_version="relationship-v0.1.0",
        calculated_at=NOW,
    )


def test_the_version_is_named() -> None:
    assert METRICS_VERSION == "metrics-v1"


@pytest.mark.parametrize(
    ("state", "active"),
    [
        (RelationshipState.ACTIVE, True),
        (RelationshipState.CLOSE, True),
        (RelationshipState.RECONNECTED, False),
        (RelationshipState.WEAK, False),
        (RelationshipState.DORMANT, False),
    ],
)
def test_active_is_active_and_close_only_and_met_again_is_counted_apart(
    state: RelationshipState, active: bool
) -> None:
    assert is_active(profile(state)) is active
    assert (state in ACTIVE_STATES) is active


def test_met_again_is_within_thirty_days_of_the_meeting_and_only_for_reconnected() -> None:
    assert REUNION_WINDOW_DAYS == 30
    assert is_reunion(profile(RelationshipState.RECONNECTED, days_ago=30), NOW)
    assert not is_reunion(profile(RelationshipState.RECONNECTED, days_ago=31), NOW)
    for state in (RelationshipState.ACTIVE, RelationshipState.DORMANT):
        assert not is_reunion(profile(state, days_ago=1), NOW)


def test_nobody_is_both_active_and_met_again() -> None:
    for state in RelationshipState:
        p = profile(state, days_ago=1)
        assert not (is_active(p) and is_reunion(p, NOW))


def test_due_to_reconnect_is_a_lapsed_relationship_the_recommendation_would_offer() -> None:
    assert RECONNECT_DUE_DAYS == 60
    assert is_reconnect_due(profile(RelationshipState.DORMANT, days_ago=61), NOW)
    assert is_reconnect_due(profile(RelationshipState.WEAK, days_ago=61, depth=0.3), NOW)
    assert not is_reconnect_due(profile(RelationshipState.DORMANT, days_ago=60), NOW)
    # An active or met-again relationship is not "due", however long since the last contact.
    for state in (RelationshipState.ACTIVE, RelationshipState.CLOSE, RelationshipState.RECONNECTED):
        assert not is_reconnect_due(profile(state, days_ago=300), NOW)
    # Too shallow a history is not offered by the recommendation, so it is not counted either.
    assert not is_reconnect_due(profile(RelationshipState.DORMANT, days_ago=300, depth=0.29), NOW)


def test_deepened_in_the_value_ledger_is_wider_than_active_on_purpose() -> None:
    assert ACTIVE_STATES | {RelationshipState.RECONNECTED} == DEEPENED_STATES


def test_the_reconnect_recommendation_uses_the_same_eligibility_as_the_count() -> None:
    from app.domain import metrics_definitions as metrics
    from app.domain import recommendation_engine as engine

    eligible = getattr(engine, "RECONNECT_ELIGIBLE_STATES")
    depth = getattr(engine, "RECONNECT_MIN_HISTORICAL_DEPTH")
    assert eligible is metrics.RECONNECT_ELIGIBLE_STATES
    assert depth == metrics.RECONNECT_MIN_HISTORICAL_DEPTH


def test_no_other_module_keeps_its_own_copy_of_these_numbers() -> None:
    app = Path(__file__).resolve().parents[2] / "app"
    offenders: list[str] = []
    for path in app.rglob("*.py"):
        if path.name == "metrics_definitions.py":
            continue
        text = path.read_text(encoding="utf-8-sig")
        for needle in ("_RECONNECT_DUE_DAYS", "_RENEWAL_DAYS", "_RECONNECTED_WINDOW_DAYS"):
            if needle in text:
                offenders.append(f"{path.relative_to(app)}: {needle}")
        if "frozenset({RelationshipState.ACTIVE, RelationshipState.CLOSE})" in text:
            offenders.append(f"{path.relative_to(app)}: its own ACTIVE+CLOSE set")
    assert offenders == []
