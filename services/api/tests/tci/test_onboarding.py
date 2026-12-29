"""The member's own 30-day plan: built from sources, kept by the member, seen by no one else."""

from collections.abc import Iterator
from datetime import UTC, date, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.infrastructure.database import Base
from app.infrastructure.persistence.tci import SqlAlchemyTciOnboardingStore
from app.tci.application.access import AccessDeniedError, AccessGate
from app.tci.application.onboarding import OnboardingService, OwnItemLimitError
from app.tci.application.service import NotVisibleError
from app.tci.domain.context import find_context
from app.tci.domain.fixtures import SYNTHETIC_TCI_V1 as DATA
from app.tci.domain.governance import Actor, TciAction, TciAuditEvent, TciRole
from app.tci.domain.onboarding import (
    MAX_OWN_ITEMS,
    OnboardingPlan,
    OwnItem,
    OwnItemBody,
    PhaseId,
    build_plan,
    current_phase,
    item_ids,
)
from tests.tci.memory import MemoryOnboarding
from tests.tci.test_api import make_client, who

A, B = "project-demo-a", "project-demo-b"
NEW = "member-demo-03"  # joined 2026-11-10: day 8 on 2026-11-17
LONG_AGO = "member-demo-01"  # joined 2026-06-01: past the first 30 days
OTHER = "member-demo-02"
BASE = "/api/v1/tci"
OWN_1 = "own-0123456789abcdef"
OWN_2 = "own-fedcba9876543210"


class Trail:
    def __init__(self) -> None:
        self.events: list[TciAuditEvent] = []

    def append(self, event: TciAuditEvent) -> None:
        self.events.append(event)

    def list_recent(self, limit: int) -> tuple[TciAuditEvent, ...]:
        return tuple(reversed(self.events))[:limit]


class World:
    def __init__(self) -> None:
        self.store = MemoryOnboarding()
        self.trail = Trail()
        self._ids = iter(range(100_000))

    def service(self, actor: str = NEW, role: TciRole = TciRole.MEMBER) -> OnboardingService:
        gate = AccessGate(
            self.trail,
            Actor(role=role, actor_id=actor),
            now=lambda: datetime(2026, 11, 17, tzinfo=UTC),
            new_id=lambda: f"tci-audit-{next(self._ids)}",
        )
        return OnboardingService(
            DATA, gate, self.store, now=lambda: datetime(2026, 11, 17, 9, 0, tzinfo=UTC)
        )


@pytest.fixture
def world() -> World:
    return World()


def items_of(plan: OnboardingPlan) -> dict[str, list[str]]:
    return {p.phase.value: [i.item_id for i in p.items] for p in plan.phases}


def labels_of(plan: OnboardingPlan, phase: PhaseId) -> list[str]:
    return [i.label for p in plan.phases if p.phase is phase for i in p.items]


def body(phase: PhaseId = PhaseId.DAYS_4_7, text: str = "先輩に質問する時間を取る") -> OwnItemBody:
    return OwnItemBody(phase=phase, text=text)


# ---- the plan is worked out from the project's own sources ----


def test_the_plan_has_the_four_periods_in_order_and_marks_today(world: World) -> None:
    plan = world.service().plan(A)
    assert [(p.phase.value, p.first_day, p.last_day) for p in plan.phases] == [
        ("days_1_3", 1, 3),
        ("days_4_7", 4, 7),
        ("days_8_14", 8, 14),
        ("days_15_30", 15, 30),
    ]
    assert plan.day_number == 8 and plan.within_window
    assert [p.phase.value for p in plan.phases if p.current] == ["days_8_14"]
    assert plan.access_scope == "self_only" and plan.data_class == "synthetic"


def test_each_project_item_has_a_usable_source_and_nothing_else_is_listed(world: World) -> None:
    plan = world.service().plan(A)
    assert labels_of(plan, PhaseId.DAYS_1_3) == [
        "案件の目的を読む",
        "案件の背景を読む",
        "必読資料を読む",
        "自分の役割を確認する",
    ]
    assert labels_of(plan, PhaseId.DAYS_4_7) == ["担当タスクを確認する", "レビューの方法を確認する"]
    # one decision is revoked and one required document has expired: neither is listed
    assert labels_of(plan, PhaseId.DAYS_8_14) == ["決まっていることを確認する"]
    for phase in plan.phases:
        for item in phase.items:
            assert item.evidence, item.label
    titles = {e.title for p in plan.phases for i in p.items for e in i.evidence}
    assert "旧手順書（架空）" not in titles
    assert "決定記録: 旧方式の扱い（架空）" not in titles


def test_a_period_with_nothing_in_it_says_so_and_leaves_the_choice_to_the_member(
    world: World,
) -> None:
    last = world.service().plan(A).phases[3]
    assert last.items == () and last.note


def test_an_item_whose_source_is_gone_is_not_listed() -> None:
    ctx = find_context(DATA, NEW, A)
    assert ctx is not None
    gone = DATA.model_copy(
        update={
            "sources": tuple(
                s.model_copy(update={"revoked": True}) if s.source_ref == "src-a-review" else s
                for s in DATA.sources
            )
        }
    )
    plan = build_plan(gone, ctx, (), ())
    assert "レビューの方法を確認する" not in labels_of(plan, PhaseId.DAYS_4_7)


def test_a_tick_on_an_item_whose_source_went_away_is_forgotten(world: World) -> None:
    """FR-TCI-05.8: when the source comes back, the item is not already ticked."""
    plan = world.service().plan(A)
    review = next(
        i.item_id for p in plan.phases for i in p.items if i.label == "レビューの方法を確認する"
    )
    world.service().tick(A, review, True)
    gone = DATA.model_copy(
        update={
            "sources": tuple(
                s.model_copy(update={"revoked": True}) if s.source_ref == "src-a-review" else s
                for s in DATA.sources
            )
        }
    )
    gate = AccessGate(
        world.trail,
        Actor(role=TciRole.MEMBER, actor_id=NEW),
        now=lambda: datetime(2026, 11, 17, tzinfo=UTC),
        new_id=lambda: "tci-audit-gone",
    )
    OnboardingService(gone, gate, world.store).plan(A)
    assert review not in world.store.checked(NEW, A)
    back = world.service().plan(A)
    assert not next(i for p in back.phases for i in p.items if i.item_id == review).done


def test_item_ids_hold_no_record_id_and_are_stable(world: World) -> None:
    first = item_ids(world.service().plan(A))
    assert first == item_ids(world.service().plan(A))
    for item_id in first:
        for record in ("src-a", "task-a", "role-a", "dec-a"):
            assert record not in item_id
        assert len(item_id) <= 25


@pytest.mark.parametrize(
    ("day", "phase"),
    [
        (None, None),
        (1, PhaseId.DAYS_1_3),
        (3, PhaseId.DAYS_1_3),
        (4, PhaseId.DAYS_4_7),
        (7, PhaseId.DAYS_4_7),
        (8, PhaseId.DAYS_8_14),
        (14, PhaseId.DAYS_8_14),
        (15, PhaseId.DAYS_15_30),
        (30, PhaseId.DAYS_15_30),
        (31, None),
    ],
)
def test_today_belongs_to_exactly_one_period_inside_the_first_thirty_days(
    day: int | None, phase: PhaseId | None
) -> None:
    assert current_phase(day) is phase


def test_after_the_first_thirty_days_the_plan_is_still_there_but_marks_no_period_as_now(
    world: World,
) -> None:
    plan = world.service(LONG_AGO).plan(A)
    assert plan.day_number is not None and plan.day_number > 30
    assert not plan.within_window
    assert not any(p.current for p in plan.phases)


def test_before_the_join_date_there_is_no_day_number() -> None:
    ctx = find_context(DATA, NEW, A)
    assert ctx is not None
    early = DATA.model_copy(update={"as_of": date(2026, 11, 1)})
    plan = build_plan(early, ctx, (), ())
    assert plan.day_number is None and not plan.within_window
    assert not any(p.current for p in plan.phases)


# ---- ticks are the member's own ----


def test_a_tick_is_kept_and_can_be_taken_back(world: World) -> None:
    service = world.service()
    target = items_of(service.plan(A))["days_1_3"][0]
    ticked = service.tick(A, target, True)
    assert [i.done for p in ticked.phases for i in p.items if i.item_id == target] == [True]
    assert sum(i.done for p in ticked.phases for i in p.items) == 1
    assert not any(i.done for p in service.tick(A, target, False).phases for i in p.items)


def test_ticking_twice_is_one_tick(world: World) -> None:
    service = world.service()
    target = items_of(service.plan(A))["days_1_3"][0]
    service.tick(A, target, True)
    service.tick(A, target, True)
    assert world.store.ticks == {(NEW, A): {target}}


def test_ticks_are_read_back_only_for_the_member_who_made_them(world: World) -> None:
    target = items_of(world.service().plan(A))["days_1_3"][0]
    world.service(NEW).tick(A, target, True)
    other = world.service(OTHER).plan(A)
    assert not any(i.done for p in other.phases for i in p.items)


def test_an_item_that_is_not_in_the_plan_cannot_be_ticked_and_looks_like_nothing(
    world: World,
) -> None:
    for item_id in ("must-000000000000", "nothing", OWN_1):
        with pytest.raises(NotVisibleError):
            world.service().tick(A, item_id, True)
    assert world.store.ticks == {}


def test_someone_elses_own_item_cannot_be_ticked_by_guessing_its_id(world: World) -> None:
    world.service(OTHER).put_own(A, OWN_1, body())
    with pytest.raises(NotVisibleError):
        world.service(NEW).tick(A, OWN_1, True)
    assert world.store.ticks == {}


# ---- the member's own items ----


def test_an_own_item_is_added_to_its_period_and_appears_marked_as_own(world: World) -> None:
    plan = world.service().put_own(A, OWN_1, body(PhaseId.DAYS_15_30, "  経費の申請方法を聞く  "))
    last = plan.phases[3]
    assert [(i.item_id, i.origin.value, i.label, i.evidence) for i in last.items] == [
        (OWN_1, "own", "経費の申請方法を聞く", ())
    ]
    assert last.note is None
    assert plan.own_items_left == MAX_OWN_ITEMS - 1


def test_the_same_id_twice_changes_the_item_instead_of_adding_another(world: World) -> None:
    service = world.service()
    service.put_own(A, OWN_1, body(PhaseId.DAYS_4_7, "最初の文"))
    plan = service.put_own(A, OWN_1, body(PhaseId.DAYS_15_30, "直した文"))
    assert len(world.store.own[(NEW, A)]) == 1
    assert labels_of(plan, PhaseId.DAYS_15_30) == ["直した文"]
    assert "最初の文" not in labels_of(plan, PhaseId.DAYS_4_7)


def test_an_own_item_can_be_ticked_and_taking_it_back_takes_its_tick_too(world: World) -> None:
    service = world.service()
    service.put_own(A, OWN_1, body())
    assert any(i.done for p in service.tick(A, OWN_1, True).phases for i in p.items)
    service.remove_own(A, OWN_1)
    assert world.store.own[(NEW, A)] == {} and world.store.ticks[(NEW, A)] == set()


def test_own_items_are_limited_and_the_limit_does_not_block_changing_one(world: World) -> None:
    service = world.service()
    ids = [f"own-{n:016x}" for n in range(MAX_OWN_ITEMS)]
    for item_id in ids:
        service.put_own(A, item_id, body())
    with pytest.raises(OwnItemLimitError):
        service.put_own(A, OWN_1, body())
    assert len(world.store.own[(NEW, A)]) == MAX_OWN_ITEMS
    assert service.put_own(A, ids[0], body(text="直す")).own_items_left == 0


def test_a_refusal_at_the_limit_is_on_the_trail_as_denied(world: World) -> None:
    """FR-TCI-05.5: not only as the allowed attempt."""
    service = world.service()
    for n in range(MAX_OWN_ITEMS):
        service.put_own(A, f"own-{n:016x}", body())
    with pytest.raises(OwnItemLimitError):
        service.put_own(A, OWN_1, body())
    last = world.trail.events[-1]
    assert (last.outcome.value, last.detail, last.target_id) == (
        "denied",
        "onboarding_own_limit",
        A,
    )


def test_own_items_of_another_member_or_project_do_not_count_against_the_limit(
    world: World,
) -> None:
    for n in range(MAX_OWN_ITEMS):
        world.service(OTHER).put_own(A, f"own-{n:016x}", body())
    assert world.service(NEW).put_own(A, OWN_1, body()).own_items_left == MAX_OWN_ITEMS - 1


def test_you_can_take_back_only_your_own_item(world: World) -> None:
    world.service(OTHER).put_own(A, OWN_1, body())
    for item_id in (OWN_1, OWN_2):
        with pytest.raises(NotVisibleError):
            world.service(NEW).remove_own(A, item_id)
    assert OWN_1 in world.store.own[(OTHER, A)]


def test_own_item_text_is_one_to_eighty_characters_and_nothing_else_is_accepted() -> None:
    for bad in ("", "   ", "あ" * 81):
        with pytest.raises(ValidationError):
            OwnItemBody(phase=PhaseId.DAYS_1_3, text=bad)
    assert OwnItemBody(phase=PhaseId.DAYS_1_3, text="あ" * 80).text == "あ" * 80
    for payload in (
        {"phase": "days_1_3", "text": "x", "actorId": OTHER},
        {"phase": "week_1", "text": "x"},
        {"phase": "days_1_3"},
    ):
        with pytest.raises(ValidationError):
            OwnItemBody.model_validate(payload)
    with pytest.raises(ValidationError):
        OwnItem(item_id="own-short", phase=PhaseId.DAYS_1_3, text="x")


# ---- reset ----


def test_reset_takes_back_every_tick_and_own_item_on_that_project_only(world: World) -> None:
    service = world.service()
    target = items_of(service.plan(A))["days_1_3"][0]
    service.tick(A, target, True)
    service.put_own(A, OWN_1, body())
    world.service(OTHER).put_own(A, OWN_2, body())
    service.reset(A)
    plan = service.plan(A)
    assert not any(i.done or i.origin.value == "own" for p in plan.phases for i in p.items)
    assert world.store.own[(OTHER, A)]


# ---- who may do what ----


def test_an_admin_can_neither_read_nor_change_a_members_plan(world: World) -> None:
    world.service().put_own(A, OWN_1, body())
    admin = world.service("admin-demo", TciRole.ADMIN)
    for call in (
        lambda: admin.plan(A),
        lambda: admin.tick(A, "goal", True),
        lambda: admin.put_own(A, OWN_2, body()),
        lambda: admin.remove_own(A, OWN_1),
        lambda: admin.reset(A),
    ):
        with pytest.raises(AccessDeniedError):
            call()
    assert set(world.store.own[(NEW, A)]) == {OWN_1} and (NEW, A) not in world.store.ticks


def test_the_new_actions_belong_to_a_member_and_never_to_an_admin() -> None:
    from app.tci.domain.governance import is_allowed

    for action in (TciAction.VIEW_ONBOARDING, TciAction.EDIT_ONBOARDING):
        assert is_allowed(TciRole.MEMBER, action)
        assert not is_allowed(TciRole.ADMIN, action)


def test_a_project_you_are_not_in_looks_like_one_that_does_not_exist(world: World) -> None:
    for project in (B, "project-nope"):
        with pytest.raises(NotVisibleError):
            world.service().plan(project)
        with pytest.raises(NotVisibleError):
            world.service().put_own(project, OWN_1, body())
        with pytest.raises(NotVisibleError):
            world.service().reset(project)
    assert world.store.own == {} and world.store.ticks == {}


def test_the_audit_holds_codes_only_never_the_text_the_item_or_whether_it_was_ticked(
    world: World,
) -> None:
    service = world.service()
    secret = "上司に聞きにくいことを聞く"
    target = items_of(service.plan(A))["days_1_3"][0]
    service.put_own(A, OWN_1, body(text=secret))
    service.tick(A, target, True)
    service.tick(A, OWN_1, True)
    service.remove_own(A, OWN_1)
    service.reset(A)
    mine = [e for e in world.trail.events if e.actor_id == NEW]
    assert {(e.action.value, e.detail) for e in mine} == {
        ("view_onboarding", "onboarding"),
        ("edit_onboarding", "onboarding_own_saved"),
        ("edit_onboarding", "onboarding_check"),
        ("edit_onboarding", "onboarding_own_removed"),
        ("edit_onboarding", "onboarding_reset"),
    }
    text = " ".join(e.model_dump_json() for e in world.trail.events)
    for word in (secret, target, OWN_1, "true", "done"):
        assert word not in text
    assert {e.target_id for e in mine} == {A}


# ---- over the wire ----


@pytest.fixture
def on() -> Iterator[TestClient]:
    yield from make_client()


@pytest.fixture
def off() -> Iterator[TestClient]:
    yield from make_client(tci=False)


def url(project: str = A, tail: str = "") -> str:
    return f"{BASE}/projects/{project}/onboarding{tail}"


def wire_plan(on: TestClient, actor: str = NEW) -> dict[str, Any]:
    response = on.get(url(), headers=who(actor))
    assert response.status_code == 200
    plan: dict[str, Any] = response.json()
    return plan


def wire_items(plan: dict[str, Any]) -> list[dict[str, Any]]:
    return [i for p in plan["phases"] for i in p["items"]]


def test_the_plan_over_the_wire_has_the_shape_the_screen_reads(on: TestClient) -> None:
    plan = wire_plan(on)
    assert plan["projectId"] == A and plan["dayNumber"] == 8 and plan["withinWindow"] is True
    assert plan["accessScope"] == "self_only" and plan["mode"] == "shadow"
    assert plan["phases"][2]["current"] is True
    assert {"itemId", "origin", "label", "detail", "evidence", "done"} <= set(wire_items(plan)[0])


def test_the_plan_is_absent_when_the_feature_is_off(off: TestClient) -> None:
    assert off.get(url(), headers=who(NEW)).status_code == 404


def test_a_tick_over_the_wire_returns_the_plan_and_survives_a_reload(on: TestClient) -> None:
    target = wire_items(wire_plan(on))[0]["itemId"]
    response = on.put(url(tail=f"/items/{target}"), json={"done": True}, headers=who(NEW))
    assert response.status_code == 200
    assert [i["done"] for i in wire_items(response.json()) if i["itemId"] == target] == [True]
    assert [i["done"] for i in wire_items(wire_plan(on)) if i["itemId"] == target] == [True]
    assert not any(i["done"] for i in wire_items(wire_plan(on, OTHER)))


def test_an_unknown_item_and_an_unknown_project_get_the_same_answer(on: TestClient) -> None:
    first = on.put(url(tail="/items/nothing"), json={"done": True}, headers=who(NEW))
    second = on.put(url(B, "/items/goal"), json={"done": True}, headers=who(NEW))
    assert first.status_code == second.status_code == 404
    assert first.json()["error"]["code"] == second.json()["error"]["code"] == "TCI_NOT_FOUND"


def test_own_items_are_added_changed_and_removed_over_the_wire(on: TestClient) -> None:
    path = url(tail=f"/own-items/{OWN_1}")
    added = on.put(path, json={"phase": "days_4_7", "text": "質問の時間"}, headers=who(NEW))
    assert added.status_code == 200
    assert OWN_1 in [i["itemId"] for i in wire_items(added.json())]
    changed = on.put(
        path, json={"phase": "days_8_14", "text": "質問の時間（直し）"}, headers=who(NEW)
    )
    assert [i["label"] for i in wire_items(changed.json()) if i["itemId"] == OWN_1] == [
        "質問の時間（直し）"
    ]
    assert OWN_1 not in [i["itemId"] for i in wire_items(wire_plan(on, OTHER))]
    assert on.delete(path, headers=who(NEW)).status_code == 204
    assert OWN_1 not in [i["itemId"] for i in wire_items(wire_plan(on))]
    assert on.delete(path, headers=who(NEW)).status_code == 404


def test_the_eleventh_own_item_is_refused_with_a_conflict(on: TestClient) -> None:
    for n in range(MAX_OWN_ITEMS):
        ok = on.put(
            url(tail=f"/own-items/own-{n:016x}"),
            json={"phase": "days_1_3", "text": "x"},
            headers=who(NEW),
        )
        assert ok.status_code == 200
    refused = on.put(
        url(tail=f"/own-items/{OWN_1}"),
        json={"phase": "days_1_3", "text": "x"},
        headers=who(NEW),
    )
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "TCI_ONBOARDING_LIMIT"


def test_an_own_item_id_must_have_the_own_form_and_a_body_cannot_name_a_person(
    on: TestClient,
) -> None:
    good = {"phase": "days_1_3", "text": "x"}
    for bad_id in ("own-short", "goal", "OWN-0123456789ABCDEF"):
        r = on.put(url(tail=f"/own-items/{bad_id}"), json=good, headers=who(NEW))
        assert r.status_code == 422
    path = url(tail=f"/own-items/{OWN_1}")
    for payload in (
        {**good, "actorId": OTHER},
        {"phase": "soon", "text": "x"},
        {"phase": "days_1_3", "text": ""},
        {"phase": "days_1_3", "text": "あ" * 81},
    ):
        assert on.put(path, json=payload, headers=who(NEW)).status_code == 422
    for tick in ({"done": "maybe"}, {}, {"done": True, "actorId": OTHER}):
        assert on.put(url(tail="/items/goal"), json=tick, headers=who(NEW)).status_code == 422


def test_reset_over_the_wire_clears_the_plan_and_leaves_other_members_alone(
    on: TestClient,
) -> None:
    on.put(
        url(tail=f"/own-items/{OWN_1}"), json={"phase": "days_1_3", "text": "x"}, headers=who(NEW)
    )
    on.put(
        url(tail=f"/own-items/{OWN_2}"), json={"phase": "days_1_3", "text": "y"}, headers=who(OTHER)
    )
    assert on.delete(url(), headers=who(NEW)).status_code == 204
    assert OWN_1 not in [i["itemId"] for i in wire_items(wire_plan(on))]
    assert OWN_2 in [i["itemId"] for i in wire_items(wire_plan(on, OTHER))]


def test_an_admin_is_refused_everywhere_and_the_refusal_is_audited(on: TestClient) -> None:
    on.put(
        url(tail=f"/own-items/{OWN_1}"), json={"phase": "days_1_3", "text": "x"}, headers=who(NEW)
    )
    admin = who("admin-demo", "admin")
    assert on.get(url(), headers=admin).status_code == 403
    assert on.put(url(tail="/items/goal"), json={"done": True}, headers=admin).status_code == 403
    assert on.delete(url(tail=f"/own-items/{OWN_1}"), headers=admin).status_code == 403
    assert on.delete(url(), headers=admin).status_code == 403
    assert OWN_1 in [i["itemId"] for i in wire_items(wire_plan(on))]
    events = on.get(f"{BASE}/audit", headers=admin).json()["events"]
    denied = [e for e in events if e["actorRole"] == "admin" and e["outcome"] == "denied"]
    assert len(denied) >= 4


def test_the_audit_over_the_wire_holds_codes_only(on: TestClient) -> None:
    secret = "誰にも見せないメモ"
    on.put(
        url(tail=f"/own-items/{OWN_1}"),
        json={"phase": "days_1_3", "text": secret},
        headers=who(NEW),
    )
    on.put(url(tail=f"/items/{OWN_1}"), json={"done": True}, headers=who(NEW))
    events = on.get(f"{BASE}/audit", headers=who("admin-demo", "admin")).json()["events"]
    text = str(events)
    for word in (secret, OWN_1):
        assert word not in text
    seen = {(e["action"], e["detail"]) for e in events if e["actorRole"] == "member"}
    assert ("edit_onboarding", "onboarding_own_saved") in seen
    assert ("edit_onboarding", "onboarding_check") in seen


# ---- the database store answers for one member and one project at a time ----


@pytest.fixture
def session() -> Iterator[Session]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with sessionmaker(engine, expire_on_commit=False)() as opened:
        yield opened
    engine.dispose()


AT = datetime(2026, 11, 17, 9, 0, tzinfo=UTC)


def own(item_id: str = OWN_1, text: str = "x") -> OwnItem:
    return OwnItem(item_id=item_id, phase=PhaseId.DAYS_4_7, text=text)


def test_the_tables_never_return_another_members_or_projects_rows(session: Session) -> None:
    store = SqlAlchemyTciOnboardingStore(session)
    store.put_own(NEW, A, own(), AT)
    store.set_checked(NEW, A, "goal", True, AT)
    for actor, project in ((OTHER, A), (NEW, B)):
        assert store.own_items(actor, project) == ()
        assert store.checked(actor, project) == frozenset()
    assert store.own_items(NEW, A) == (own(),) and store.checked(NEW, A) == {"goal"}


def test_a_later_save_replaces_the_item_and_a_tick_is_one_row(session: Session) -> None:
    store = SqlAlchemyTciOnboardingStore(session)
    store.put_own(NEW, A, own(text="first"), AT)
    store.put_own(NEW, A, own(text="second"), AT)
    store.set_checked(NEW, A, "goal", True, AT)
    store.set_checked(NEW, A, "goal", True, AT)
    assert [o.text for o in store.own_items(NEW, A)] == ["second"]
    assert store.checked(NEW, A) == {"goal"}
    store.set_checked(NEW, A, "goal", False, AT)
    store.set_checked(NEW, A, "goal", False, AT)
    assert store.checked(NEW, A) == frozenset()


def test_forgetting_ticks_removes_only_those_of_that_member_and_project(session: Session) -> None:
    store = SqlAlchemyTciOnboardingStore(session)
    for actor, project in ((NEW, A), (OTHER, A), (NEW, B)):
        store.set_checked(actor, project, "goal", True, AT)
        store.set_checked(actor, project, "review", True, AT)
    store.forget_checks(NEW, A, frozenset({"review"}))
    assert store.checked(NEW, A) == {"goal"}
    assert store.checked(OTHER, A) == {"goal", "review"}
    assert store.checked(NEW, B) == {"goal", "review"}


def test_removing_an_item_removes_its_tick_and_only_that_members_rows(session: Session) -> None:
    store = SqlAlchemyTciOnboardingStore(session)
    for actor in (NEW, OTHER):
        store.put_own(actor, A, own(), AT)
        store.set_checked(actor, A, OWN_1, True, AT)
    store.remove_own(NEW, A, OWN_1)
    assert store.own_items(NEW, A) == () and store.checked(NEW, A) == frozenset()
    assert store.own_items(OTHER, A) == (own(),) and store.checked(OTHER, A) == {OWN_1}


def test_clearing_removes_that_members_rows_on_that_project_only(session: Session) -> None:
    store = SqlAlchemyTciOnboardingStore(session)
    for actor, project in ((NEW, A), (NEW, B), (OTHER, A)):
        store.put_own(actor, project, own(), AT)
        store.set_checked(actor, project, "goal", True, AT)
    store.clear(NEW, A)
    assert store.own_items(NEW, A) == () and store.checked(NEW, A) == frozenset()
    assert store.own_items(NEW, B) and store.checked(NEW, B)
    assert store.own_items(OTHER, A) and store.checked(OTHER, A)


def test_own_items_come_back_in_the_order_they_were_added(session: Session) -> None:
    store = SqlAlchemyTciOnboardingStore(session)
    store.put_own(NEW, A, own(OWN_2, "first"), datetime(2026, 11, 17, 9, 0, tzinfo=UTC))
    store.put_own(NEW, A, own(OWN_1, "second"), datetime(2026, 11, 17, 9, 5, tzinfo=UTC))
    assert [o.text for o in store.own_items(NEW, A)] == ["first", "second"]
