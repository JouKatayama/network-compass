"""What the relationship numbers mean, in one place (D5 of the v7 redesign, decided 2026-12-11).

Before this, three screens counted "active" in three ways, and "due to reconnect" and "met
again" each had two definitions. A number now means the same wherever it is shown. Change a
definition here and bump METRICS_VERSION; nothing else should hold its own copy.
"""

from datetime import datetime, timedelta

from app.domain.enums import RelationshipState
from app.domain.relationships import RelationshipProfile

METRICS_VERSION = "metrics-v1"

# "Active": a relationship the member currently keeps up. Met-again is counted apart (below).
ACTIVE_STATES = frozenset({RelationshipState.ACTIVE, RelationshipState.CLOSE})

# "Met again": a relationship that had lapsed and was picked up, within this many days of the
# meeting that picked it up. Not part of "active".
REUNION_STATE = RelationshipState.RECONNECTED
REUNION_WINDOW_DAYS = 30

# "Deepened" (the value ledger: a person the member contacted is now in one of these states).
# Wider than "active" on purpose: being met again is exactly the outcome a contact aims for.
DEEPENED_STATES = ACTIVE_STATES | {REUNION_STATE}

# "Due to reconnect": a lapsed relationship that the reconnect recommendation would also offer,
# and that has not had a meaningful contact for this many days.
RECONNECT_ELIGIBLE_STATES = frozenset({RelationshipState.DORMANT, RelationshipState.WEAK})
RECONNECT_MIN_HISTORICAL_DEPTH = 0.3
RECONNECT_DUE_DAYS = 60


def is_active(profile: RelationshipProfile) -> bool:
    return profile.state in ACTIVE_STATES


def is_reunion(profile: RelationshipProfile, now: datetime) -> bool:
    """Met again lately. Dated by the meeting itself, which a recalculation never moves."""
    return profile.state == REUNION_STATE and (
        now - profile.last_meaningful_interaction_at
    ) <= timedelta(days=REUNION_WINDOW_DAYS)


def is_reconnect_due(profile: RelationshipProfile, now: datetime) -> bool:
    return (
        profile.state in RECONNECT_ELIGIBLE_STATES
        and profile.historical_depth >= RECONNECT_MIN_HISTORICAL_DEPTH
        and profile.last_meaningful_interaction_at is not None
        and (now - profile.last_meaningful_interaction_at) > timedelta(days=RECONNECT_DUE_DAYS)
    )
