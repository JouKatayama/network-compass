"""Before/after comparison of two runs, per purpose (FR-033, FR-042)."""

from enum import StrEnum

from app.tste.domain.base import TsteModel
from app.tste.domain.scenario import ObjectiveMetrics, Scenario, ScenarioPurpose, ScenarioRun

GENERATED = (
    ScenarioPurpose.DELIVERY,
    ScenarioPurpose.BALANCED,
    ScenarioPurpose.GROWTH,
    ScenarioPurpose.OPPORTUNITY,
    ScenarioPurpose.RESILIENCE,
    ScenarioPurpose.REALIGN,
)


class ChangeStatus(StrEnum):
    UNCHANGED = "unchanged"
    CHANGED = "changed"
    APPEARED = "appeared"
    DISAPPEARED = "disappeared"


class MetricDelta(TsteModel):
    metric: str
    before: float | None
    after: float | None


class AssignmentChange(TsteModel):
    role_id: str
    before_person_id: str | None
    after_person_id: str | None


class PurposeChange(TsteModel):
    purpose: ScenarioPurpose
    status: ChangeStatus
    before_scenario_id: str | None
    after_scenario_id: str | None
    assignment_changes: tuple[AssignmentChange, ...] = ()
    metric_deltas: tuple[MetricDelta, ...] = ()


class RunDiff(TsteModel):
    snapshot_changed: bool
    purposes: tuple[PurposeChange, ...]


def _scenario_for(run: ScenarioRun, purpose: ScenarioPurpose) -> Scenario | None:
    return next((s for s in run.scenarios if purpose in s.purposes), None)


def _numeric(metrics: ObjectiveMetrics) -> dict[str, float | None]:
    return {
        name: (None if value is None else float(value))
        for name, value in metrics.model_dump().items()
    }


def diff_runs(before: ScenarioRun, after: ScenarioRun) -> RunDiff:
    changes: list[PurposeChange] = []
    for purpose in GENERATED:
        old, new = _scenario_for(before, purpose), _scenario_for(after, purpose)
        if old is None and new is None:
            continue
        if old is None or new is None:
            changes.append(
                PurposeChange(
                    purpose=purpose,
                    status=ChangeStatus.APPEARED if old is None else ChangeStatus.DISAPPEARED,
                    before_scenario_id=old.scenario_id if old else None,
                    after_scenario_id=new.scenario_id if new else None,
                )
            )
            continue
        before_team = {a.role_id: a.person_id for a in old.proposal.assignments}
        after_team = {a.role_id: a.person_id for a in new.proposal.assignments}
        moves = tuple(
            AssignmentChange(
                role_id=role_id,
                before_person_id=before_team.get(role_id),
                after_person_id=after_team.get(role_id),
            )
            for role_id in sorted(set(before_team) | set(after_team))
            if before_team.get(role_id) != after_team.get(role_id)
        )
        old_values, new_values = _numeric(old.metrics), _numeric(new.metrics)
        deltas = tuple(
            MetricDelta(metric=name, before=old_values[name], after=new_values[name])
            for name in old_values
            if old_values[name] != new_values[name]
        )
        changes.append(
            PurposeChange(
                purpose=purpose,
                status=(
                    ChangeStatus.CHANGED
                    if moves or deltas or old.scenario_id != new.scenario_id
                    else ChangeStatus.UNCHANGED
                ),
                before_scenario_id=old.scenario_id,
                after_scenario_id=new.scenario_id,
                assignment_changes=moves,
                metric_deltas=deltas,
            )
        )
    return RunDiff(
        snapshot_changed=before.metadata.snapshot_hash != after.metadata.snapshot_hash,
        purposes=tuple(changes),
    )
