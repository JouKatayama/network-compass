from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Protocol
from uuid import uuid4

from app.tste.application.personal_views import (
    IncomingRequest,
    MyDecision,
    MyOffer,
    MyProfile,
    MyRole,
    RunSupportRequest,
)
from app.tste.application.scenario_service import (
    ScenarioService,
    UnknownRunError,
)
from app.tste.domain.dataset import TsteDataset
from app.tste.domain.decision import (
    ConfirmationRecord,
    DecisionRecord,
    build_view,
    member_slot,
)
from app.tste.domain.enums import AcceptanceStatus
from app.tste.domain.governance import Actor
from app.tste.domain.models import SharedPreference, SupportOffer, SupportRequest
from app.tste.domain.personal import (
    AnswerResponse,
    OfferInput,
    PersonInputs,
    PreferenceInput,
    StoredSupportRequest,
    SupportRequestInput,
    build_offer,
    build_preference,
    committed_hours,
    revoke_preference,
)


class UnknownPersonError(LookupError):
    """The caller is not a person in this dataset."""


class UnknownOfferError(LookupError):
    pass


class UnknownRequestError(LookupError):
    pass


class PersonStore(Protocol):
    def load_inputs(self, dataset_id: str) -> PersonInputs: ...

    def save_preference(self, dataset_id: str, preference: SharedPreference) -> None: ...

    def save_offer(self, dataset_id: str, offer: SupportOffer) -> None: ...

    def save_request(self, stored: StoredSupportRequest) -> None: ...

    def get_request(self, request_id: str) -> StoredSupportRequest | None: ...

    def list_requests(self, dataset_id: str) -> tuple[StoredSupportRequest, ...]: ...


class DecisionSource(Protocol):
    def list_all(self) -> tuple[DecisionRecord, ...]: ...

    def list_confirmations(self, decision_id: str) -> tuple[ConfirmationRecord, ...]: ...


class PersonalService:
    """What a person declares about themselves, and the requests made of them.

    Everything here is scoped to one person. Nothing is inferred; nothing is shown to others
    unless the person disclosed it for a purpose (HC-T3, HC-T6).
    """

    def __init__(
        self,
        scenarios: ScenarioService,
        store: PersonStore,
        decisions: DecisionSource,
        *,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        new_id: Callable[[], str] = lambda: uuid4().hex[:12],
    ) -> None:
        self._scenarios = scenarios
        self._store = store
        self._decisions = decisions
        self._now = now
        self._new_id = new_id

    # ---- helpers ---------------------------------------------------------------------------

    def _context(self, dataset_id: str, person_id: str) -> tuple[date, TsteDataset]:
        entry, dataset, _ = self._scenarios.current_dataset(dataset_id)
        if person_id not in {p.person_id for p in dataset.persons}:
            raise UnknownPersonError(person_id)
        return entry.as_of, dataset

    @staticmethod
    def _known_skills(dataset: TsteDataset) -> set[str]:
        skills = {s.skill_id for r in dataset.roles for s in r.required_skills}
        return skills | {e.skill_id for e in dataset.evidence}

    def _check_skills(self, dataset: TsteDataset, skill_ids: tuple[str, ...]) -> None:
        unknown = [s for s in skill_ids if s not in self._known_skills(dataset)]
        if unknown:
            raise ValueError(f"unknown skill: {unknown[0]}")

    @staticmethod
    def _check_expiry(as_of: date, expires_at: date | None) -> None:
        if expires_at is not None and expires_at < as_of:
            raise ValueError("expires_at must not be in the past")

    # ---- my profile ------------------------------------------------------------------------

    def profile(self, dataset_id: str, person_id: str) -> MyProfile:
        as_of, dataset = self._context(dataset_id, person_id)
        person = next(p for p in dataset.persons if p.person_id == person_id)
        preference = next((p for p in dataset.preferences if p.person_id == person_id), None)
        in_effect = preference is not None and any(
            preference.is_usable_for(purpose, as_of) for purpose in preference.disclosure_scope
        )
        return MyProfile(
            dataset_id=dataset_id,
            person_id=person_id,
            pseudonym=person.pseudonym,
            as_of=as_of,
            preference=preference,
            preference_in_effect=in_effect,
            offers=tuple(
                MyOffer(
                    offer=o,
                    in_effect=o.is_usable(as_of),
                    committed_hours=committed_hours(dataset.support_requests, o.offer_id),
                )
                for o in dataset.support_offers
                if o.expert_person_id == person_id
            ),
            skill_options=tuple(sorted(self._known_skills(dataset))),
        )

    def save_preference(self, dataset_id: str, person_id: str, data: PreferenceInput) -> MyProfile:
        as_of, dataset = self._context(dataset_id, person_id)
        self._check_skills(dataset, data.stretch_skill_ids)
        self._check_expiry(as_of, data.expires_at)
        self._store.save_preference(dataset_id, build_preference(person_id, data))
        return self.profile(dataset_id, person_id)

    def revoke_preference(self, dataset_id: str, person_id: str) -> MyProfile:
        _, dataset = self._context(dataset_id, person_id)
        current = next((p for p in dataset.preferences if p.person_id == person_id), None)
        if current is not None:
            self._store.save_preference(dataset_id, revoke_preference(current))
        return self.profile(dataset_id, person_id)

    # ---- my support offers -----------------------------------------------------------------

    def create_offer(self, dataset_id: str, person_id: str, data: OfferInput) -> MyProfile:
        as_of, dataset = self._context(dataset_id, person_id)
        self._check_skills(dataset, data.skill_ids)
        self._check_expiry(as_of, data.expires_at)
        offer_id = f"offer-{person_id}-{self._new_id()}"
        self._store.save_offer(dataset_id, build_offer(offer_id, person_id, data, revoked=False))
        return self.profile(dataset_id, person_id)

    def _own_offer(self, dataset: TsteDataset, person_id: str, offer_id: str) -> SupportOffer:
        offer = next((o for o in dataset.support_offers if o.offer_id == offer_id), None)
        if offer is None or offer.expert_person_id != person_id:
            raise UnknownOfferError(offer_id)
        return offer

    def update_offer(
        self, dataset_id: str, person_id: str, offer_id: str, data: OfferInput
    ) -> MyProfile:
        as_of, dataset = self._context(dataset_id, person_id)
        current = self._own_offer(dataset, person_id, offer_id)
        self._check_skills(dataset, data.skill_ids)
        self._check_expiry(as_of, data.expires_at)
        promised = committed_hours(dataset.support_requests, offer_id)
        if data.max_hours_per_week < promised:
            raise ValueError("the limit is below hours already promised on this offer")
        self._store.save_offer(
            dataset_id, build_offer(offer_id, person_id, data, revoked=current.revoked)
        )
        return self.profile(dataset_id, person_id)

    def revoke_offer(self, dataset_id: str, person_id: str, offer_id: str) -> MyProfile:
        _, dataset = self._context(dataset_id, person_id)
        current = self._own_offer(dataset, person_id, offer_id)
        self._store.save_offer(dataset_id, current.model_copy(update={"revoked": True}))
        return self.profile(dataset_id, person_id)

    # ---- requests made of me ---------------------------------------------------------------

    def _incoming(self, dataset: TsteDataset, stored: StoredSupportRequest) -> IncomingRequest:
        role = next(r for r in dataset.roles if r.role_id == stored.request.role_id)
        project = next(p for p in dataset.projects if p.project_id == role.project_id)
        return IncomingRequest(
            request_id=stored.request.request_id,
            offer_id=stored.request.offer_id,
            role_id=role.role_id,
            role_title=role.title,
            project_name=project.name,
            hours_per_week=stored.request.hours_per_week,
            acceptance_status=stored.request.acceptance_status,
            requested_by_role=stored.requested_by_role,
            created_at=stored.created_at,
            answered_at=stored.answered_at,
            purpose=stored.purpose,
            needed_by=stored.needed_by,
            withdrawn_at=stored.withdrawn_at,
        )

    def incoming_requests(self, dataset_id: str, person_id: str) -> tuple[IncomingRequest, ...]:
        _, dataset = self._context(dataset_id, person_id)
        mine = {o.offer_id for o in dataset.support_offers if o.expert_person_id == person_id}
        return tuple(
            self._incoming(dataset, s)
            for s in self._store.list_requests(dataset_id)
            if s.request.offer_id in mine
        )

    def answer_request(
        self, request_id: str, person_id: str, response: AnswerResponse
    ) -> IncomingRequest:
        stored = self._store.get_request(request_id)
        if stored is None:
            raise UnknownRequestError(request_id)
        as_of, dataset = self._context(stored.dataset_id, person_id)
        offer = next(
            (o for o in dataset.support_offers if o.offer_id == stored.request.offer_id), None
        )
        if offer is None or offer.expert_person_id != person_id:
            raise UnknownRequestError(request_id)
        if stored.withdrawn_at is not None:
            raise ValueError("the requester has withdrawn this request")
        if stored.request.acceptance_status is not AcceptanceStatus.PENDING:
            raise ValueError("this request has already been answered")
        accepting = response is AnswerResponse.ACCEPT
        if accepting and not offer.is_usable(as_of):
            raise ValueError("this support offer is no longer available")
        answered = stored.model_copy(
            update={
                "request": stored.request.model_copy(
                    update={
                        "acceptance_status": (
                            AcceptanceStatus.ACCEPTED if accepting else AcceptanceStatus.DECLINED
                        )
                    }
                ),
                "answered_at": self._now(),
            }
        )
        self._store.save_request(answered)
        return self._incoming(dataset, answered)

    # ---- requests sent by PL / Staffing ----------------------------------------------------

    def request_support(
        self, run_id: str, actor: Actor, data: SupportRequestInput
    ) -> RunSupportRequest:
        stored_run = self._scenarios.get_run(run_id)
        entry, dataset, _ = self._scenarios.current_dataset(stored_run.dataset_id)
        offer = next((o for o in dataset.support_offers if o.offer_id == data.offer_id), None)
        if offer is None or not offer.is_usable(entry.as_of):
            raise ValueError("this support offer is not available")
        if data.role_id not in {r.role_id for r in dataset.roles}:
            raise ValueError(f"unknown role: {data.role_id}")
        if any(
            r.offer_id == data.offer_id
            and r.role_id == data.role_id
            and r.acceptance_status is not AcceptanceStatus.DECLINED
            for r in dataset.support_requests
        ):
            raise ValueError("a request for this role and expert already exists")
        remaining = offer.max_hours_per_week - committed_hours(
            dataset.support_requests, data.offer_id
        )
        if data.hours_per_week > remaining:
            raise ValueError("the expert's declared limit would be exceeded")
        if data.needed_by is not None and data.needed_by < entry.as_of:
            raise ValueError("the date it is needed by has already passed")
        stored = StoredSupportRequest(
            request=SupportRequest(
                request_id=f"req-{self._new_id()}",
                offer_id=data.offer_id,
                role_id=data.role_id,
                hours_per_week=data.hours_per_week,
                acceptance_status=AcceptanceStatus.PENDING,
            ),
            dataset_id=stored_run.dataset_id,
            run_id=run_id,
            requested_by_role=actor.role,
            requested_by_id=actor.actor_id,
            created_at=self._now(),
            purpose=data.purpose,
            needed_by=data.needed_by,
        )
        self._store.save_request(stored)
        return self._run_view(dataset, stored)

    def withdraw_request(self, run_id: str, request_id: str, actor: Actor) -> RunSupportRequest:
        """The person who sent a request takes it back (UI-27). Kept for the trail; the hours it
        held are released and a new request for the same role and expert may be sent."""
        stored = self._store.get_request(request_id)
        # The sender is the same actor in the same role. A verified identity always carries an id;
        # a demo PL without one is matched by role alone, which is all the demo claim proves.
        if (
            stored is None
            or stored.run_id != run_id
            or (stored.requested_by_id, stored.requested_by_role) != (actor.actor_id, actor.role)
        ):
            raise UnknownRequestError(request_id)
        if stored.withdrawn_at is not None:
            raise ValueError("this request has already been withdrawn")
        if stored.request.acceptance_status is AcceptanceStatus.DECLINED:
            raise ValueError("a declined request cannot be withdrawn")
        stored_run = self._scenarios.get_run(run_id)
        _, dataset, _ = self._scenarios.current_dataset(stored_run.dataset_id)
        withdrawn = stored.model_copy(update={"withdrawn_at": self._now()})
        self._store.save_request(withdrawn)
        return self._run_view(dataset, withdrawn)

    def _run_view(self, dataset: TsteDataset, stored: StoredSupportRequest) -> RunSupportRequest:
        offer = next(o for o in dataset.support_offers if o.offer_id == stored.request.offer_id)
        expert = next(p for p in dataset.persons if p.person_id == offer.expert_person_id)
        role = next(r for r in dataset.roles if r.role_id == stored.request.role_id)
        return RunSupportRequest(
            request_id=stored.request.request_id,
            offer_id=offer.offer_id,
            expert_pseudonym=expert.pseudonym,
            role_id=role.role_id,
            role_title=role.title,
            hours_per_week=stored.request.hours_per_week,
            acceptance_status=stored.request.acceptance_status,
            created_at=stored.created_at,
            answered_at=stored.answered_at,
            purpose=stored.purpose,
            needed_by=stored.needed_by,
            withdrawn_at=stored.withdrawn_at,
        )

    def run_requests(self, run_id: str) -> tuple[RunSupportRequest, ...]:
        stored_run = self._scenarios.get_run(run_id)
        _, dataset, _ = self._scenarios.current_dataset(stored_run.dataset_id)
        return tuple(
            self._run_view(dataset, s)
            for s in self._store.list_requests(stored_run.dataset_id)
            if s.run_id == run_id
        )

    # ---- recommendations that involve me ---------------------------------------------------

    def my_decisions(self, dataset_id: str, person_id: str) -> tuple[MyDecision, ...]:
        _, dataset = self._context(dataset_id, person_id)
        titles = {r.role_id: r.title for r in dataset.roles}
        slot = member_slot(person_id)
        found: list[MyDecision] = []
        for decision in self._decisions.list_all():
            if slot not in decision.required_slots:
                continue
            try:
                if self._scenarios.get_run(decision.run_id).dataset_id != dataset_id:
                    continue
            except UnknownRunError:
                continue
            view = build_view(decision, self._decisions.list_confirmations(decision.decision_id))
            mine = next(s for s in view.slots if s.slot == slot)
            found.append(
                MyDecision(
                    decision_id=decision.decision_id,
                    created_at=decision.created_at,
                    kind=decision.kind,
                    status=view.status,
                    my_slot=slot,
                    my_state=mine.state,
                    my_roles=tuple(
                        MyRole(
                            role_id=a.role_id,
                            role_title=titles.get(a.role_id, a.role_id),
                            is_stretch=a.is_stretch,
                        )
                        for a in decision.final_assignments
                        if a.person_id == person_id
                    ),
                    has_open_conditions=view.has_open_conditions,
                    decided_by_role=decision.decided_by_role,
                )
            )
        return tuple(found)
