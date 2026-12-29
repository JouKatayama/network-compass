"""Executive Overview indicators (TSTE-008 Slice C). Pure and deterministic.

Three kinds, never mixed: ``computed`` from the latest run's synthetic scenarios, ``recorded`` from
this system's own records, and ``not_measured``. A measurement that does not exist carries no
number at all: nothing here estimates, extrapolates or fills in a value. The data is synthetic, so
none of it is a business outcome.
"""

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from enum import StrEnum
from statistics import median
from typing import Self

from pydantic import model_validator

from app.tste.domain.base import TsteModel
from app.tste.domain.decision import DecisionRecord
from app.tste.domain.enums import AcceptanceStatus
from app.tste.domain.personal import StoredSupportRequest
from app.tste.domain.scenario import ScenarioRun


class IndicatorKind(StrEnum):
    COMPUTED = "computed"
    RECORDED = "recorded"
    NOT_MEASURED = "not_measured"


class IndicatorId(StrEnum):
    SCENARIOS_OFFERED = "scenarios_offered"
    PURPOSES_COVERED = "purposes_covered"
    VERIFIED_SKILL_COVERAGE = "verified_skill_coverage"
    UNCONFIRMED_ITEMS = "unconfirmed_items"
    SCENARIOS_WITH_UNFILLED_CRITICAL_ROLE = "scenarios_with_unfilled_critical_role"
    DECISION_LEAD_TIME_SECONDS = "decision_lead_time_seconds"
    DECISIONS_RECORDED = "decisions_recorded"
    SUPPORT_ACCEPTANCE_SHARE = "support_acceptance_share"
    SUPPORT_RESPONSE_TIME_SECONDS = "support_response_time_seconds"
    TIME_TO_STAFF = "time_to_staff"
    REWORK = "rework"
    TIME_TO_PRODUCTIVITY = "time_to_productivity"
    MEMBER_BUY_IN = "member_buy_in"
    USEFULNESS_SHARE = "usefulness_share"
    FINANCIAL_BENEFIT = "financial_benefit"


KIND_OF: dict[IndicatorId, IndicatorKind] = {
    IndicatorId.SCENARIOS_OFFERED: IndicatorKind.COMPUTED,
    IndicatorId.PURPOSES_COVERED: IndicatorKind.COMPUTED,
    IndicatorId.VERIFIED_SKILL_COVERAGE: IndicatorKind.COMPUTED,
    IndicatorId.UNCONFIRMED_ITEMS: IndicatorKind.COMPUTED,
    IndicatorId.SCENARIOS_WITH_UNFILLED_CRITICAL_ROLE: IndicatorKind.COMPUTED,
    IndicatorId.DECISION_LEAD_TIME_SECONDS: IndicatorKind.RECORDED,
    IndicatorId.DECISIONS_RECORDED: IndicatorKind.RECORDED,
    IndicatorId.SUPPORT_ACCEPTANCE_SHARE: IndicatorKind.RECORDED,
    IndicatorId.SUPPORT_RESPONSE_TIME_SECONDS: IndicatorKind.RECORDED,
    IndicatorId.TIME_TO_STAFF: IndicatorKind.NOT_MEASURED,
    IndicatorId.REWORK: IndicatorKind.NOT_MEASURED,
    IndicatorId.TIME_TO_PRODUCTIVITY: IndicatorKind.NOT_MEASURED,
    IndicatorId.MEMBER_BUY_IN: IndicatorKind.NOT_MEASURED,
    IndicatorId.USEFULNESS_SHARE: IndicatorKind.NOT_MEASURED,
    IndicatorId.FINANCIAL_BENEFIT: IndicatorKind.NOT_MEASURED,
}


class Indicator(TsteModel):
    """A single value, or a range over the proposed scenarios. ``None`` means "not measured"."""

    indicator_id: IndicatorId
    kind: IndicatorKind
    value: float | None = None
    minimum: float | None = None
    maximum: float | None = None
    sample_size: int | None = None

    @model_validator(mode="after")
    def _numbers_only_where_measured(self) -> Self:
        if self.kind is not KIND_OF[self.indicator_id]:
            raise ValueError("kind does not match the indicator")
        numbers = (self.value, self.minimum, self.maximum, self.sample_size)
        if self.kind is IndicatorKind.NOT_MEASURED and any(n is not None for n in numbers):
            raise ValueError("an indicator that is not measured must not carry a number")
        if (self.minimum is None) != (self.maximum is None):
            raise ValueError("minimum and maximum come together")
        if self.minimum is not None and self.maximum is not None and self.minimum > self.maximum:
            raise ValueError("minimum is above maximum")
        if self.value is not None and self.minimum is not None:
            raise ValueError("an indicator is either a single value or a range")
        return self


class KpiOverview(TsteModel):
    dataset_id: str
    generated_at: datetime
    data_class: str = "synthetic"
    based_on_run_id: str | None
    based_on_run_at: datetime | None
    runs_recorded: int
    indicators: tuple[Indicator, ...]


def _utc(moment: datetime) -> datetime:
    return moment.replace(tzinfo=UTC) if moment.tzinfo is None else moment.astimezone(UTC)


def _single(indicator_id: IndicatorId, value: float | None, sample: int | None = None) -> Indicator:
    return Indicator(
        indicator_id=indicator_id,
        kind=KIND_OF[indicator_id],
        value=value,
        sample_size=sample if value is not None else None,
    )


def _range(indicator_id: IndicatorId, values: Sequence[float]) -> Indicator:
    return Indicator(
        indicator_id=indicator_id,
        kind=KIND_OF[indicator_id],
        minimum=min(values) if values else None,
        maximum=max(values) if values else None,
    )


def computed_indicators(latest: ScenarioRun | None) -> tuple[Indicator, ...]:
    """From the latest run's scenarios only. No run yet means no number, not a zero."""
    if latest is None:
        return (
            _single(IndicatorId.SCENARIOS_OFFERED, None),
            _single(IndicatorId.PURPOSES_COVERED, None),
            _range(IndicatorId.VERIFIED_SKILL_COVERAGE, ()),
            _range(IndicatorId.UNCONFIRMED_ITEMS, ()),
            _single(IndicatorId.SCENARIOS_WITH_UNFILLED_CRITICAL_ROLE, None),
        )
    scenarios = latest.scenarios
    return (
        _single(IndicatorId.SCENARIOS_OFFERED, float(len(scenarios))),
        _single(
            IndicatorId.PURPOSES_COVERED,
            float(len({purpose for s in scenarios for purpose in s.purposes})),
        ),
        _range(
            IndicatorId.VERIFIED_SKILL_COVERAGE,
            [s.metrics.verified_skill_coverage for s in scenarios],
        ),
        _range(
            IndicatorId.UNCONFIRMED_ITEMS, [float(s.metrics.unconfirmed_items) for s in scenarios]
        ),
        _single(
            IndicatorId.SCENARIOS_WITH_UNFILLED_CRITICAL_ROLE,
            float(sum(1 for s in scenarios if s.evaluation.unfilled_critical_role_ids)),
        ),
    )


def recorded_indicators(
    run_created: Mapping[str, datetime],
    decisions: Sequence[DecisionRecord],
    requests: Sequence[StoredSupportRequest],
) -> tuple[Indicator, ...]:
    """From this system's own records. Counts are real zeros; times need at least one sample."""
    in_scope = [d for d in decisions if d.run_id in run_created]

    first_decision: dict[str, datetime] = {}
    for decision in in_scope:
        moment = _utc(decision.created_at)
        if decision.run_id not in first_decision or moment < first_decision[decision.run_id]:
            first_decision[decision.run_id] = moment
    lead_times = [
        max((moment - _utc(run_created[run_id])).total_seconds(), 0.0)
        for run_id, moment in first_decision.items()
    ]

    answered = [r for r in requests if r.request.acceptance_status is not AcceptanceStatus.PENDING]
    # FR-TSTE-14.3: a request taken back (withdrawn by the sender, or an acceptance revoked by the
    # person) is left out of the share, both above and below the line. Its answer still counts
    # for the response time, because the answer was given.
    standing = [r for r in answered if r.withdrawn_at is None and r.revoked_at is None]
    accepted = [r for r in standing if r.request.acceptance_status is AcceptanceStatus.ACCEPTED]
    response_times = [
        max((_utc(r.answered_at) - _utc(r.created_at)).total_seconds(), 0.0)
        for r in answered
        if r.answered_at is not None
    ]

    return (
        _single(
            IndicatorId.DECISION_LEAD_TIME_SECONDS,
            median(lead_times) if lead_times else None,
            len(lead_times),
        ),
        _single(IndicatorId.DECISIONS_RECORDED, float(len(in_scope))),
        _single(
            IndicatorId.SUPPORT_ACCEPTANCE_SHARE,
            len(accepted) / len(standing) if standing else None,
            len(standing),
        ),
        _single(
            IndicatorId.SUPPORT_RESPONSE_TIME_SECONDS,
            median(response_times) if response_times else None,
            len(response_times),
        ),
    )


def not_measured_indicators() -> tuple[Indicator, ...]:
    return tuple(
        Indicator(indicator_id=i, kind=IndicatorKind.NOT_MEASURED)
        for i, kind in KIND_OF.items()
        if kind is IndicatorKind.NOT_MEASURED
    )
