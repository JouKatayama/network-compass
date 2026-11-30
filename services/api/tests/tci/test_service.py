"""The member-facing service on its own: the display limit and what the audit records."""

from datetime import UTC, datetime

import pytest

from app.tci.application.access import AccessDeniedError, AccessGate
from app.tci.application.service import ContextService, NotVisibleError
from app.tci.domain.context import MAX_SHOWN
from app.tci.domain.fixtures import SYNTHETIC_TCI_V1 as DATA
from app.tci.domain.governance import Actor, TciAction, TciAuditEvent, TciRole
from app.tci.domain.models import TciDataset
from tests.tci.memory import MemoryFeedback, MemoryPreferences

A, B = "project-demo-a", "project-demo-b"


class Memory:
    def __init__(self) -> None:
        self.events: list[TciAuditEvent] = []

    def append(self, event: TciAuditEvent) -> None:
        self.events.append(event)

    def list_recent(self, limit: int) -> tuple[TciAuditEvent, ...]:
        return tuple(reversed(self.events))[:limit]


def service(
    actor: str = "member-demo-01", role: TciRole = TciRole.MEMBER, data: TciDataset = DATA
) -> tuple[ContextService, Memory]:
    store = Memory()
    counter = iter(range(10_000))
    gate = AccessGate(
        store,
        Actor(role=role, actor_id=actor),
        now=lambda: datetime(2026, 11, 17, tzinfo=UTC),
        new_id=lambda: f"tci-audit-{next(counter)}",
    )
    return ContextService(data, gate, MemoryFeedback(), MemoryPreferences()), store


def with_extra_assets(count: int) -> TciDataset:
    template = DATA.assets[0]
    extra = tuple(
        template.model_copy(update={"asset_id": f"asset-extra-{i}", "name": f"追加資料{i}"})
        for i in range(count)
    )
    return DATA.model_copy(update={"assets": DATA.assets + extra})


@pytest.mark.parametrize(
    ("extra", "shown", "more"), [(3, 4, False), (4, 5, False), (5, 5, True), (9, 5, True)]
)
def test_no_more_than_the_limit_is_shown_and_more_is_admitted_only_when_there_is_more(
    extra: int, shown: int, more: bool
) -> None:
    listed = service(data=with_extra_assets(extra))[0].recommendations(A)
    assert (len(listed.items), listed.has_more) == (shown, more)
    assert MAX_SHOWN == 5


def test_the_limit_cuts_the_end_of_a_fixed_order_and_never_reorders() -> None:
    data = with_extra_assets(9)
    listed = service(data=data)[0].recommendations(A)
    assert [i.target_ref for i in listed.items] == sorted(
        (i.target_ref for i in listed.items),
        key=lambda t: (t != "asset-design-template", t),
    )


def test_a_hidden_project_is_recorded_as_denied_for_that_target_and_nothing_more() -> None:
    svc, store = service()
    with pytest.raises(NotVisibleError):
        svc.brief(B)
    assert [(e.action, e.outcome.value, e.target_id) for e in store.events] == [
        (TciAction.VIEW_BRIEF, "allowed", B),
        (TciAction.VIEW_BRIEF, "denied", B),
    ]


def test_an_unknown_recommendation_is_recorded_as_denied() -> None:
    svc, store = service()
    with pytest.raises(NotVisibleError):
        svc.explanation("tci-rec-nothing")
    assert store.events[-1].outcome.value == "denied"
    assert store.events[-1].action is TciAction.VIEW_EXPLANATION


def test_an_administrator_is_refused_before_anything_is_looked_up() -> None:
    svc, store = service("admin-demo", TciRole.ADMIN)
    for call in (lambda: svc.projects(), lambda: svc.brief(A), lambda: svc.recommendations(A)):
        with pytest.raises(AccessDeniedError):
            call()
    assert {e.outcome.value for e in store.events} == {"denied"}
    assert len(store.events) == 3


def test_the_audit_holds_codes_and_ids_and_never_what_was_shown() -> None:
    svc, store = service()
    svc.projects()
    svc.brief(A)
    svc.recommendations(A)
    text = " ".join(e.model_dump_json() for e in store.events)
    for word in ("テンプレート", "設計", "目的", "架空"):
        assert word not in text
