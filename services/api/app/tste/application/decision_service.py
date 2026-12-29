from collections.abc import Callable
from datetime import UTC, datetime
from typing import Protocol
from uuid import uuid4

from app.tste.application.scenario_service import ScenarioService
from app.tste.domain.decision import (
    ConfirmationRecord,
    ConfirmationRequest,
    ConfirmationResponse,
    DecisionKind,
    DecisionRecord,
    DecisionRequest,
    DecisionView,
    OverrideRecord,
    build_view,
    member_slot,
    required_slots_for,
    role_for_slot,
    team_key,
)
from app.tste.domain.diff import AssignmentChange
from app.tste.domain.evaluation import ConstraintResult, ConstraintStatus
from app.tste.domain.governance import Actor, TsteRole
from app.tste.domain.proposal import Assignment


class UnknownDecisionError(LookupError):
    pass


class InvalidDecisionError(ValueError):
    pass


class DecisionBlockedError(ValueError):
    """The team breaks hard constraints, so it can never be recorded as a recommendation."""

    def __init__(self, blocking: tuple[ConstraintResult, ...]) -> None:
        super().__init__("; ".join(r.message for r in blocking)[:300])
        self.blocking = blocking


class DecisionStore(Protocol):
    def save_decision(
        self, decision: DecisionRecord, confirmations: tuple[ConfirmationRecord, ...] = ()
    ) -> None:
        """The decision and the confirmations that come with it, together or not at all
        (FR-TSTE-09.11)."""
        ...

    def save_confirmation(self, confirmation: ConfirmationRecord) -> None: ...

    def get_decision(self, decision_id: str) -> DecisionRecord | None: ...

    def list_decisions(self, run_id: str) -> tuple[DecisionRecord, ...]: ...

    def list_confirmations(self, decision_id: str) -> tuple[ConfirmationRecord, ...]: ...


class DecisionService:
    """Records human decisions. It never writes to HR or staffing systems (HC-T5)."""

    def __init__(
        self,
        scenarios: ScenarioService,
        store: DecisionStore,
        *,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        new_id: Callable[[], str] = lambda: uuid4().hex,
    ) -> None:
        self._scenarios = scenarios
        self._store = store
        self._now = now
        self._new_id = new_id

    def _view(self, decision: DecisionRecord) -> DecisionView:
        return build_view(decision, self._store.list_confirmations(decision.decision_id))

    def _confirmation(
        self, decision_id: str, slot: str, response: ConfirmationResponse, actor: Actor
    ) -> ConfirmationRecord:
        return ConfirmationRecord(
            confirmation_id=f"conf-{self._new_id()}",
            decision_id=decision_id,
            slot=slot,
            response=response,
            by_role=actor.role,
            by_id=actor.actor_id,
            created_at=self._now(),
        )

    def _confirm(
        self, decision_id: str, slot: str, response: ConfirmationResponse, actor: Actor
    ) -> None:
        self._store.save_confirmation(self._confirmation(decision_id, slot, response, actor))

    def record(self, run_id: str, actor: Actor, request: DecisionRequest) -> DecisionView:
        stored = self._scenarios.get_run(run_id)
        scenario = None
        if request.scenario_id is not None:
            scenario = next(
                (s for s in stored.run.scenarios if s.scenario_id == request.scenario_id), None
            )
            if scenario is None:
                raise InvalidDecisionError(f"unknown scenario for this run: {request.scenario_id}")

        final: tuple[Assignment, ...] = ()
        feasibility = None
        open_conditions: tuple[str, ...] = ()
        override: OverrideRecord | None = None
        slots: tuple[str, ...] = ()

        if request.kind is DecisionKind.RECOMMEND and scenario is not None:
            original = scenario.proposal.assignments
            final = request.assignments if request.assignments is not None else original
            checked = self._scenarios.evaluate_team(run_id, final)
            if checked.blocking:
                raise DecisionBlockedError(checked.blocking)
            feasibility = checked.evaluation.feasibility
            open_conditions = tuple(
                r.message
                for r in checked.evaluation.results
                if r.status is not ConstraintStatus.PASSED
            )
            if team_key(final) != team_key(original):
                if request.rationale is None:
                    raise InvalidDecisionError(
                        "a team that differs from the AI proposal needs a rationale"
                    )
                before_team = {a.role_id: a.person_id for a in original}
                after_team = {a.role_id: a.person_id for a in final}
                override = OverrideRecord(
                    before=original,
                    after=final,
                    changes=tuple(
                        AssignmentChange(
                            role_id=role_id,
                            before_person_id=before_team.get(role_id),
                            after_person_id=after_team.get(role_id),
                        )
                        for role_id in sorted(set(before_team) | set(after_team))
                        if before_team.get(role_id) != after_team.get(role_id)
                    ),
                    feasibility=feasibility,
                )
            slots = required_slots_for(final)

        decision = DecisionRecord(
            decision_id=f"dec-{self._new_id()}",
            run_id=run_id,
            scenario_id=request.scenario_id,
            kind=request.kind,
            rationale=request.rationale,
            decided_by_role=actor.role,
            decided_by_id=actor.actor_id,
            created_at=self._now(),
            snapshot_hash=stored.run.metadata.snapshot_hash,
            final_assignments=final,
            feasibility_at_decision=feasibility,
            open_conditions=open_conditions,
            required_slots=slots,
            override=override,
        )
        # The person who recommends has, by doing so, confirmed their own slot. Stored with the
        # decision in one commit, so a decision is never left without it (FR-TSTE-09.11).
        own = (
            (
                self._confirmation(
                    decision.decision_id, actor.role.value, ConfirmationResponse.CONFIRM, actor
                ),
            )
            if request.kind is DecisionKind.RECOMMEND
            and actor.role in (TsteRole.PL, TsteRole.STAFFING)
            else ()
        )
        self._store.save_decision(decision, own)
        return self._view(decision)

    def confirm(self, decision_id: str, actor: Actor, request: ConfirmationRequest) -> DecisionView:
        decision = self._store.get_decision(decision_id)
        if decision is None:
            raise UnknownDecisionError(decision_id)
        if request.slot not in decision.required_slots:
            raise InvalidDecisionError("this decision does not need that confirmation")
        if role_for_slot(request.slot) is not actor.role:
            raise InvalidDecisionError("this confirmation belongs to a different role")
        if actor.role is TsteRole.MEMBER and request.slot != member_slot(actor.actor_id or ""):
            raise InvalidDecisionError("a member can only answer for themselves")
        self._confirm(decision_id, request.slot, request.response, actor)
        return self._view(decision)

    def list(self, run_id: str) -> tuple[DecisionView, ...]:
        self._scenarios.get_run(run_id)
        return tuple(self._view(d) for d in self._store.list_decisions(run_id))

    def get(self, decision_id: str) -> DecisionView:
        decision = self._store.get_decision(decision_id)
        if decision is None:
            raise UnknownDecisionError(decision_id)
        return self._view(decision)
