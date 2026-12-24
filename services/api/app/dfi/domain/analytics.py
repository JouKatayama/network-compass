"""Process-level analysis of judgment requests (S4). Pure and deterministic.

Only the kind of judgment is a dimension. There is no person, role or reviewer anywhere in the
output, so nothing here can rank or time an individual. Small cells are suppressed: the minimum
cell size is a decision for Privacy and the Data Owner (DR-29), so it is a setting that starts
unset. While it is unset every number is shown, and the report says plainly that it is only fit
for synthetic data.
"""

from collections import defaultdict
from collections.abc import Mapping
from datetime import date
from statistics import median
from typing import Literal

from pydantic import AwareDatetime

from app.dfi.domain.base import DfiModel, Identifier
from app.dfi.domain.enums import EventType, JudgmentStatus
from app.dfi.domain.flow import JudgmentEvent, is_overdue
from app.dfi.domain.request import JudgmentRequest

S = JudgmentStatus

OPEN = frozenset({S.PENDING_REVIEW, S.NEEDS_INFORMATION, S.ESCALATION_REQUESTED})
RECORDED = frozenset({S.AGREED_ON_RECORD, S.DECLINED_ON_RECORD})
# A request that was cancelled as a draft was never submitted, so it is not a judgment at all.
SUBMITTED = OPEN | RECORDED | {S.WITHDRAWN}

UNDECIDED_NOTICE = (
    "少数セルの閾値が未決定です（DR-29）。この表示は合成データ専用で、実データには使えません。"
)


# Where to look first in a kind of judgment, from shown numbers only (a hidden number never
# produces a hint, or the hint would give it away). About the process, never about a person.
Attention = Literal["overdue", "returned", "escalated"]


class AnalyticsCell(DfiModel):
    decision_type: Identifier
    suppressed: bool
    # None means "not shown", never "zero". A shown zero is a real zero.
    submitted: int | None = None
    open: int | None = None
    recorded: int | None = None
    withdrawn: int | None = None
    overdue: int | None = None
    escalated: int | None = None
    # Requests that were asked for more information at least once (sent back to the requester).
    returned: int | None = None
    median_hours_to_record: float | None = None
    attention: tuple[Attention, ...] | None = None  # None on a hidden cell


class AnalyticsReport(DfiModel):
    min_cell: int | None
    threshold_decided: bool
    notice: str | None
    cells: tuple[AnalyticsCell, ...]
    # The days of the first and the last submission counted. None when nothing is counted.
    period_start: date | None = None
    period_end: date | None = None


def _hours_to_record(events: tuple[JudgmentEvent, ...]) -> float | None:
    ordered = sorted(events, key=lambda e: e.occurred_at)
    start = next((e for e in ordered if e.event_type is EventType.SUBMIT), None)
    end = next(
        (
            e
            for e in ordered
            if e.event_type in (EventType.RECORD_AGREEMENT, EventType.RECORD_DECLINE)
        ),
        None,
    )
    if start is None or end is None or end.occurred_at < start.occurred_at:
        return None
    return (end.occurred_at - start.occurred_at).total_seconds() / 3600


def _submitted_on(events: tuple[JudgmentEvent, ...]) -> date | None:
    times = [e.occurred_at for e in events if e.event_type is EventType.SUBMIT]
    return min(times).date() if times else None


def _attention(
    overdue: int | None, returned: int | None, escalated: int | None
) -> tuple[Attention, ...]:
    found: list[Attention] = []
    if overdue:
        found.append("overdue")
    if returned:
        found.append("returned")
    if escalated:
        found.append("escalated")
    return tuple(found)


def _shown(value: int, min_cell: int | None) -> bool:
    return min_cell is None or value == 0 or value >= min_cell


def summarize(
    requests: tuple[JudgmentRequest, ...],
    events: Mapping[str, tuple[JudgmentEvent, ...]],
    *,
    now: AwareDatetime,
    min_cell: int | None,
) -> AnalyticsReport:
    if min_cell is not None and min_cell < 2:
        raise ValueError("a minimum cell size below 2 hides nobody")
    groups: dict[str, list[JudgmentRequest]] = defaultdict(list)
    for request in requests:
        if request.status in SUBMITTED:
            groups[request.decision_type].append(request)

    cells = []
    for decision_type in sorted(groups):
        rows = groups[decision_type]
        open_ = [r for r in rows if r.status in OPEN]
        recorded = [r for r in rows if r.status in RECORDED]
        withdrawn = [r for r in rows if r.status is S.WITHDRAWN]
        # The three parts add up to the whole, so if any part would be hidden the whole cell is:
        # otherwise a hidden part could be worked out from the rest.
        parts = (len(rows), len(open_), len(recorded), len(withdrawn))
        if not all(_shown(n, min_cell) for n in parts):
            cells.append(AnalyticsCell(decision_type=decision_type, suppressed=True))
            continue
        overdue = sum(1 for r in open_ if is_overdue(r, now))
        escalated = sum(
            1
            for r in rows
            if any(e.event_type is EventType.ESCALATE for e in events.get(r.request_id, ()))
        )
        returned = sum(
            1
            for r in rows
            if any(
                e.event_type is EventType.REQUEST_INFORMATION for e in events.get(r.request_id, ())
            )
        )
        hours = [
            h for r in recorded if (h := _hours_to_record(events.get(r.request_id, ()))) is not None
        ]
        shown_overdue = overdue if _shown(overdue, min_cell) else None
        shown_escalated = escalated if _shown(escalated, min_cell) else None
        shown_returned = returned if _shown(returned, min_cell) else None
        cells.append(
            AnalyticsCell(
                decision_type=decision_type,
                suppressed=False,
                attention=_attention(shown_overdue, shown_returned, shown_escalated),
                submitted=len(rows),
                open=len(open_),
                recorded=len(recorded),
                withdrawn=len(withdrawn),
                overdue=shown_overdue,
                escalated=shown_escalated,
                returned=shown_returned,
                median_hours_to_record=(
                    round(median(hours), 2)
                    if hours and (min_cell is None or len(hours) >= min_cell)
                    else None
                ),
            )
        )
    days = [
        d
        for rows in groups.values()
        for r in rows
        if (d := _submitted_on(events.get(r.request_id, ()))) is not None
    ]
    return AnalyticsReport(
        period_start=min(days) if days else None,
        period_end=max(days) if days else None,
        min_cell=min_cell,
        threshold_decided=min_cell is not None,
        notice=UNDECIDED_NOTICE if min_cell is None else None,
        cells=tuple(cells),
    )
