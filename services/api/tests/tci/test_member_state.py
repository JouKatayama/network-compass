"""ADR-017 Slice 2: a member's feedback and display choice. Theirs alone, and never a signal."""

import re
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.infrastructure.database import Base
from app.infrastructure.persistence.tci import (
    SqlAlchemyTciFeedbackStore,
    SqlAlchemyTciPreferenceStore,
)
from app.tci.application.access import AccessDeniedError, AccessGate
from app.tci.application.service import ContextService, NotVisibleError
from app.tci.domain.enums import ItemKind
from app.tci.domain.fixtures import SYNTHETIC_TCI_V1 as DATA
from app.tci.domain.governance import Actor, TciAction, TciAuditEvent, TciRole
from app.tci.domain.preferences import RETENTION_DAYS, FeedbackBody, FeedbackLabel, Settings
from tests.tci.memory import MemoryFeedback, MemoryPreferences
from tests.tci.test_api import make_client, who

A = "project-demo-a"
BASE = "/api/v1/tci"
ME = "member-demo-03"  # joined recently: has both a work item and a document
OTHER = "member-demo-02"
APP = Path(__file__).resolve().parents[2] / "app"


class Trail:
    def __init__(self) -> None:
        self.events: list[TciAuditEvent] = []

    def append(self, event: TciAuditEvent) -> None:
        self.events.append(event)

    def list_recent(self, limit: int) -> tuple[TciAuditEvent, ...]:
        return tuple(reversed(self.events))[:limit]


class World:
    """One set of stores shared by every member, like the real database."""

    def __init__(self) -> None:
        self.feedback = MemoryFeedback()
        self.preferences = MemoryPreferences()
        self.trail = Trail()
        self._ids = iter(range(100_000))

    def service(self, actor: str = ME, role: TciRole = TciRole.MEMBER) -> ContextService:
        gate = AccessGate(
            self.trail,
            Actor(role=role, actor_id=actor),
            now=lambda: datetime(2026, 11, 17, tzinfo=UTC),
            new_id=lambda: f"tci-audit-{next(self._ids)}",
        )
        return ContextService(
            DATA,
            gate,
            self.feedback,
            self.preferences,
            now=lambda: datetime(2026, 11, 17, 9, 0, tzinfo=UTC),
        )


@pytest.fixture
def world() -> World:
    return World()


def first_id(world: World, actor: str = ME, kind: ItemKind | None = None) -> str:
    items = world.service(actor).recommendations(A).items
    return next(r.recommendation_id for r in items if kind is None or r.item_kind is kind)


# ---- feedback is saved for the member and read back for the member ----


def test_feedback_is_saved_for_the_member_and_replaces_the_earlier_answer(world: World) -> None:
    rid = first_id(world)
    service = world.service()
    service.give_feedback(rid, FeedbackLabel.USEFUL)
    service.give_feedback(rid, FeedbackLabel.WRONG_INFO)
    entries = service.feedback(A).entries
    assert [(e.recommendation_id, e.label) for e in entries] == [(rid, FeedbackLabel.WRONG_INFO)]
    assert len(world.feedback.rows) == 1


def test_feedback_is_read_back_only_for_the_member_who_gave_it(world: World) -> None:
    world.service(ME).give_feedback(first_id(world, ME), FeedbackLabel.USEFUL)
    world.service(OTHER).give_feedback(first_id(world, OTHER), FeedbackLabel.NOT_NEEDED)
    mine = {(e.recommendation_id, e.label) for e in world.service(ME).feedback(A).entries}
    theirs = {(e.recommendation_id, e.label) for e in world.service(OTHER).feedback(A).entries}
    assert mine == {(first_id(world, ME), FeedbackLabel.USEFUL)}
    assert theirs == {(first_id(world, OTHER), FeedbackLabel.NOT_NEEDED)}
    assert not mine & theirs


def test_a_member_with_no_feedback_gets_an_empty_list_not_an_error(world: World) -> None:
    assert world.service().feedback(A).entries == ()


def test_feedback_about_something_you_are_not_shown_is_refused_like_an_unknown_id(
    world: World,
) -> None:
    someone_elses = first_id(world, OTHER)
    for rid in (someone_elses, "tci-rec-nothing"):
        with pytest.raises(NotVisibleError):
            world.service().give_feedback(rid, FeedbackLabel.USEFUL)
    assert world.feedback.rows == {}
    denied = [e for e in world.trail.events if e.action is TciAction.SUBMIT_FEEDBACK]
    assert {
        e.outcome.value for e in denied if e.target_id in (someone_elses, "tci-rec-nothing")
    } == {
        "allowed",
        "denied",
    }


def test_feedback_for_a_project_you_are_not_in_looks_like_one_that_does_not_exist(
    world: World,
) -> None:
    for project in ("project-demo-b", "project-nope"):
        with pytest.raises(NotVisibleError):
            world.service().feedback(project)


def test_feedback_cannot_be_given_with_an_unknown_label() -> None:
    for bad in ("great", "5", "", "USEFUL"):
        with pytest.raises(ValidationError):
            FeedbackBody.model_validate({"label": bad})
    with pytest.raises(ValidationError):
        FeedbackBody.model_validate({"label": "useful", "actorId": "member-demo-01"})


# ---- feedback is about the information and moves nothing else ----


@pytest.mark.parametrize("label", [FeedbackLabel.USEFUL, FeedbackLabel.NOT_NEEDED])
def test_feedback_other_than_wrong_info_changes_nothing_about_what_is_shown(
    world: World, label: FeedbackLabel
) -> None:
    before = world.service().recommendations(A)
    for item in before.items:
        world.service().give_feedback(item.recommendation_id, label)
    assert world.service().recommendations(A) == before


# ---- wrong information sets an item aside, for that member only ----


def test_an_item_marked_wrong_leaves_the_members_list_and_is_kept_apart(world: World) -> None:
    rid = first_id(world)
    before = world.service().recommendations(A)
    world.service().give_feedback(rid, FeedbackLabel.WRONG_INFO)
    after = world.service().recommendations(A)
    assert rid not in [r.recommendation_id for r in after.items]
    assert [r.recommendation_id for r in after.hidden] == [rid]
    assert [r.recommendation_id for r in after.items] == [
        r.recommendation_id for r in before.items if r.recommendation_id != rid
    ]


def test_only_wrong_info_sets_an_item_aside(world: World) -> None:
    for label in (FeedbackLabel.USEFUL, FeedbackLabel.NOT_NEEDED):
        world.service().give_feedback(first_id(world), label)
        listed = world.service().recommendations(A)
        assert listed.hidden == ()


def test_another_label_brings_the_item_back(world: World) -> None:
    rid = first_id(world)
    service = world.service()
    service.give_feedback(rid, FeedbackLabel.WRONG_INFO)
    service.give_feedback(rid, FeedbackLabel.USEFUL)
    listed = service.recommendations(A)
    assert rid in [r.recommendation_id for r in listed.items] and listed.hidden == ()


def test_the_next_candidate_takes_the_place_of_one_set_aside(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.tci.application.service.MAX_SHOWN", 1)
    service = world.service()
    first = service.recommendations(A)
    assert len(first.items) == 1 and first.has_more
    service.give_feedback(first.items[0].recommendation_id, FeedbackLabel.WRONG_INFO)
    after = service.recommendations(A)
    assert len(after.items) == 1 and not after.has_more
    assert after.items[0].recommendation_id != first.items[0].recommendation_id
    assert [r.recommendation_id for r in after.hidden] == [first.items[0].recommendation_id]


def test_setting_an_item_aside_is_invisible_to_every_other_member(world: World) -> None:
    before = world.service(OTHER).recommendations(A)
    for item in world.service(ME).recommendations(A).items:
        world.service(ME).give_feedback(item.recommendation_id, FeedbackLabel.WRONG_INFO)
    assert world.service(ME).recommendations(A).items == ()
    assert world.service(OTHER).recommendations(A) == before
    assert world.service(OTHER).recommendations(A).hidden == ()


def test_the_hidden_list_follows_the_members_choice_of_kinds(world: World) -> None:
    service = world.service()
    work = first_id(world, kind=ItemKind.WORK)
    service.give_feedback(work, FeedbackLabel.WRONG_INFO)
    service.save_settings(Settings(shown_kinds=(ItemKind.KNOWLEDGE,)))
    assert service.recommendations(A).hidden == ()
    service.save_settings(Settings())
    assert [r.recommendation_id for r in service.recommendations(A).hidden] == [work]


def test_a_kind_the_member_hid_is_neither_explained_nor_reacted_to_but_can_be_taken_back(
    world: World,
) -> None:
    service = world.service()
    work = first_id(world, kind=ItemKind.WORK)
    service.give_feedback(work, FeedbackLabel.USEFUL)
    service.save_settings(Settings(shown_kinds=(ItemKind.KNOWLEDGE,)))
    with pytest.raises(NotVisibleError):
        service.explanation(work)
    with pytest.raises(NotVisibleError):
        service.give_feedback(work, FeedbackLabel.WRONG_INFO)
    assert world.feedback.rows[(ME, work)][0] is FeedbackLabel.USEFUL
    service.withdraw_feedback(work)
    assert world.feedback.rows == {}
    service.save_settings(Settings())
    assert service.explanation(work).recommendation.recommendation_id == work


def test_taking_back_the_reaction_returns_the_item_and_removes_the_row(world: World) -> None:
    rid = first_id(world)
    service = world.service()
    service.give_feedback(rid, FeedbackLabel.WRONG_INFO)
    service.withdraw_feedback(rid)
    assert world.feedback.rows == {}
    listed = service.recommendations(A)
    assert rid in [r.recommendation_id for r in listed.items] and listed.hidden == ()
    service.withdraw_feedback(rid)  # nothing left to take back is not an error


def test_taking_back_touches_only_that_members_row(world: World) -> None:
    mine, theirs = first_id(world, ME), first_id(world, OTHER)
    world.service(ME).give_feedback(mine, FeedbackLabel.WRONG_INFO)
    world.service(OTHER).give_feedback(theirs, FeedbackLabel.WRONG_INFO)
    world.service(ME).withdraw_feedback(mine)
    assert list(world.feedback.rows) == [(OTHER, theirs)]


def test_taking_back_something_you_are_not_shown_is_refused_like_an_unknown_id(
    world: World,
) -> None:
    other = first_id(world, OTHER)
    world.service(OTHER).give_feedback(other, FeedbackLabel.WRONG_INFO)
    for rid in (other, "tci-rec-nothing"):
        with pytest.raises(NotVisibleError):
            world.service(ME).withdraw_feedback(rid)
    assert (OTHER, other) in world.feedback.rows


def test_a_member_can_take_back_everything_and_only_their_own(world: World) -> None:
    mine, theirs = first_id(world, ME), first_id(world, OTHER)
    for rid in [r.recommendation_id for r in world.service(ME).recommendations(A).items]:
        world.service(ME).give_feedback(rid, FeedbackLabel.USEFUL)
    world.service(OTHER).give_feedback(theirs, FeedbackLabel.WRONG_INFO)
    world.service(ME).withdraw_all_feedback()
    assert list(world.feedback.rows) == [(OTHER, theirs)]
    assert mine in [r.recommendation_id for r in world.service(ME).recommendations(A).items]
    world.service(ME).withdraw_all_feedback()  # nothing left is not an error


def test_taking_back_everything_returns_the_hidden_items_and_leaves_the_choice_of_kinds(
    world: World,
) -> None:
    service = world.service()
    service.save_settings(Settings(shown_kinds=(ItemKind.WORK,)))
    rid = first_id(world)
    service.give_feedback(rid, FeedbackLabel.WRONG_INFO)
    assert service.recommendations(A).hidden
    service.withdraw_all_feedback()
    assert service.recommendations(A).hidden == ()
    assert service.settings().shown_kinds == (ItemKind.WORK,)


def test_an_administrator_cannot_take_back_everything(world: World) -> None:
    world.service().give_feedback(first_id(world), FeedbackLabel.USEFUL)
    with pytest.raises(AccessDeniedError):
        world.service("admin-demo", TciRole.ADMIN).withdraw_all_feedback()
    assert len(world.feedback.rows) == 1


def test_an_administrator_cannot_take_feedback_back(world: World) -> None:
    rid = first_id(world)
    world.service().give_feedback(rid, FeedbackLabel.WRONG_INFO)
    with pytest.raises(AccessDeniedError):
        world.service("admin-demo", TciRole.ADMIN).withdraw_feedback(rid)
    assert len(world.feedback.rows) == 1


def test_other_members_lists_are_unaffected_by_my_feedback(world: World) -> None:
    before = world.service(OTHER).recommendations(A)
    for item in world.service(ME).recommendations(A).items:
        world.service(ME).give_feedback(item.recommendation_id, FeedbackLabel.NOT_NEEDED)
    assert world.service(OTHER).recommendations(A) == before


# ---- who may do it ----


@pytest.mark.parametrize(
    "call",
    [
        lambda s, rid: s.give_feedback(rid, FeedbackLabel.USEFUL),
        lambda s, rid: s.feedback(A),
        lambda s, rid: s.settings(),
        lambda s, rid: s.save_settings(Settings()),
    ],
)
def test_an_administrator_can_neither_give_nor_read_feedback_or_settings(
    world: World, call: Any
) -> None:
    rid = first_id(world)
    with pytest.raises(AccessDeniedError):
        call(world.service("admin-demo", TciRole.ADMIN), rid)
    assert world.feedback.rows == {} and world.preferences.rows == {}


def test_the_audit_holds_codes_and_never_the_label_or_the_choice(world: World) -> None:
    rid = first_id(world)
    service = world.service()
    service.give_feedback(rid, FeedbackLabel.WRONG_INFO)
    service.save_settings(Settings(shown_kinds=(ItemKind.WORK,)))
    mine = [
        e
        for e in world.trail.events
        if e.action in (TciAction.SUBMIT_FEEDBACK, TciAction.EDIT_SETTINGS)
    ]
    assert {(e.action.value, e.detail) for e in mine} == {
        ("submit_feedback", "feedback"),
        ("edit_settings", "settings"),
    }
    service.withdraw_feedback(rid)
    service.withdraw_all_feedback()
    assert {
        ("submit_feedback", "feedback_withdrawn"),
        ("submit_feedback", "feedback_withdrawn_all"),
    } <= {(e.action.value, e.detail) for e in world.trail.events}
    text = " ".join(e.model_dump_json() for e in world.trail.events)
    for word in ("wrong_info", "useful", "not_needed", "knowledge", '"work"'):
        assert word not in text


# ---- the display choice ----


def test_settings_default_to_showing_every_kind(world: World) -> None:
    assert world.service().settings().shown_kinds == (ItemKind.KNOWLEDGE, ItemKind.WORK)
    kinds = {r.item_kind for r in world.service().recommendations(A).items}
    assert kinds == {ItemKind.KNOWLEDGE, ItemKind.WORK}


def test_a_choice_hides_the_other_kind_in_the_members_own_list_only(world: World) -> None:
    world.service(ME).save_settings(Settings(shown_kinds=(ItemKind.KNOWLEDGE,)))
    mine = {r.item_kind for r in world.service(ME).recommendations(A).items}
    assert mine == {ItemKind.KNOWLEDGE}
    assert world.service(ME).settings().shown_kinds == (ItemKind.KNOWLEDGE,)
    assert world.service(OTHER).settings().shown_kinds == (ItemKind.KNOWLEDGE, ItemKind.WORK)
    assert "member-demo-02" not in world.preferences.rows


def test_choosing_nothing_shows_nothing_and_it_can_be_undone(world: World) -> None:
    service = world.service()
    service.save_settings(Settings(shown_kinds=()))
    listed = service.recommendations(A)
    assert (listed.items, listed.has_more) == ((), False)
    service.save_settings(Settings())
    assert service.recommendations(A).items


def test_has_more_follows_what_the_member_chose_to_see(world: World) -> None:
    service = world.service()
    all_kinds = service.recommendations(A)
    service.save_settings(Settings(shown_kinds=(ItemKind.WORK,)))
    only_work = service.recommendations(A)
    assert len(only_work.items) <= len(all_kinds.items)
    assert all(r.item_kind is ItemKind.WORK for r in only_work.items)


def test_a_choice_is_kept_once_each_in_a_fixed_order() -> None:
    chosen = Settings(shown_kinds=(ItemKind.WORK, ItemKind.KNOWLEDGE, ItemKind.WORK))
    assert chosen.shown_kinds == (ItemKind.KNOWLEDGE, ItemKind.WORK)


def test_settings_refuse_unknown_kinds_and_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        Settings.model_validate({"shownKinds": ["people"]})
    with pytest.raises(ValidationError):
        Settings.model_validate({"shownKinds": ["work"], "actorId": "member-demo-01"})


# ---- over the wire, with the real database ----


@pytest.fixture
def on() -> Iterator[TestClient]:
    yield from make_client()


def rec_id(client: TestClient, actor: str = ME, kind: str | None = None) -> str:
    items = client.get(f"{BASE}/projects/{A}/recommendations", headers=who(actor)).json()["items"]
    return str(next(i["recommendationId"] for i in items if kind is None or i["itemKind"] == kind))


def put_feedback(client: TestClient, rid: str, label: str, actor: str = ME) -> Any:
    return client.put(
        f"{BASE}/recommendations/{rid}/feedback", json={"label": label}, headers=who(actor)
    )


def test_with_the_flag_off_the_new_routes_do_not_exist() -> None:
    for client in make_client(tci=False):
        assert client.get(f"{BASE}/me/settings", headers=who()).status_code == 404
        assert client.put(f"{BASE}/me/settings", json={}, headers=who()).status_code == 404
        assert client.get(f"{BASE}/projects/{A}/feedback", headers=who()).status_code == 404
        assert put_feedback(client, "tci-rec-x", "useful").status_code == 404
        assert not [p for p in client.get("/openapi.json").json()["paths"] if "/tci" in p]


def test_with_the_flag_on_the_new_routes_are_documented(on: TestClient) -> None:
    paths = on.get("/openapi.json").json()["paths"]
    assert "put" in paths[f"{BASE}/recommendations/{{recommendation_id}}/feedback"]
    assert "get" in paths[f"{BASE}/projects/{{project_id}}/feedback"]
    assert {"get", "put"} <= set(paths[f"{BASE}/me/settings"])


def test_feedback_survives_between_requests_and_a_second_answer_replaces_it(
    on: TestClient,
) -> None:
    rid = rec_id(on)
    first = put_feedback(on, rid, "useful")
    assert first.status_code == 200
    assert first.json() == {"recommendationId": rid, "label": "useful"}
    assert put_feedback(on, rid, "not_needed").status_code == 200
    listed = on.get(f"{BASE}/projects/{A}/feedback", headers=who(ME)).json()
    assert listed["entries"] == [{"recommendationId": rid, "label": "not_needed"}]


def test_another_member_sees_none_of_it(on: TestClient) -> None:
    put_feedback(on, rec_id(on), "wrong_info")
    theirs = on.get(f"{BASE}/projects/{A}/feedback", headers=who(OTHER)).json()
    assert theirs["entries"] == []
    assert "wrong_info" not in str(theirs)


def test_someone_elses_id_and_an_unknown_id_get_the_same_answer_and_save_nothing(
    on: TestClient,
) -> None:
    theirs = put_feedback(on, rec_id(on, OTHER), "useful")
    unknown = put_feedback(on, "tci-rec-nothing", "useful")
    assert theirs.status_code == unknown.status_code == 404
    assert theirs.json()["error"]["code"] == unknown.json()["error"]["code"]
    assert on.get(f"{BASE}/projects/{A}/feedback", headers=who(ME)).json()["entries"] == []


def test_a_bad_label_or_an_extra_field_is_refused(on: TestClient) -> None:
    rid = rec_id(on)
    for payload in ({"label": "great"}, {"label": "useful", "actorId": OTHER}, {}):
        response = on.put(f"{BASE}/recommendations/{rid}/feedback", json=payload, headers=who(ME))
        assert response.status_code == 422
    assert on.get(f"{BASE}/projects/{A}/feedback", headers=who(ME)).json()["entries"] == []


def test_over_the_wire_a_wrong_item_moves_to_hidden_and_comes_back_when_taken_back(
    on: TestClient,
) -> None:
    rid = rec_id(on)
    assert put_feedback(on, rid, "wrong_info").status_code == 200
    url = f"{BASE}/projects/{A}/recommendations"
    body = on.get(url, headers=who(ME)).json()
    assert rid not in [i["recommendationId"] for i in body["items"]]
    assert [i["recommendationId"] for i in body["hidden"]] == [rid]
    assert on.get(url, headers=who(OTHER)).json()["hidden"] == []
    deleted = on.delete(f"{BASE}/recommendations/{rid}/feedback", headers=who(ME))
    assert deleted.status_code == 204 and deleted.content == b""
    again = on.get(url, headers=who(ME)).json()
    assert rid in [i["recommendationId"] for i in again["items"]] and again["hidden"] == []
    assert on.get(f"{BASE}/projects/{A}/feedback", headers=who(ME)).json()["entries"] == []


def test_over_the_wire_everything_can_be_taken_back_for_the_caller_alone(on: TestClient) -> None:
    mine, theirs = rec_id(on, ME), rec_id(on, OTHER)
    put_feedback(on, mine, "wrong_info")
    put_feedback(on, theirs, "useful", OTHER)
    gone = on.delete(f"{BASE}/me/feedback", headers=who(ME))
    assert gone.status_code == 204 and gone.content == b""
    assert on.get(f"{BASE}/projects/{A}/feedback", headers=who(ME)).json()["entries"] == []
    other = on.get(f"{BASE}/projects/{A}/feedback", headers=who(OTHER)).json()["entries"]
    assert other == [{"recommendationId": theirs, "label": "useful"}]
    assert on.delete(f"{BASE}/me/feedback", headers=who("admin-demo", "admin")).status_code == 403


def test_taking_back_over_the_wire_refuses_unknown_ids_and_administrators(
    on: TestClient,
) -> None:
    rid = rec_id(on)
    theirs = on.delete(f"{BASE}/recommendations/{rec_id(on, OTHER)}/feedback", headers=who(ME))
    unknown = on.delete(f"{BASE}/recommendations/tci-rec-nothing/feedback", headers=who(ME))
    assert theirs.status_code == unknown.status_code == 404
    admin = on.delete(f"{BASE}/recommendations/{rid}/feedback", headers=who("admin-demo", "admin"))
    assert admin.status_code == 403


def test_an_administrator_is_refused_everywhere_here(on: TestClient) -> None:
    admin = who("admin-demo", "admin")
    rid = rec_id(on)
    assert on.get(f"{BASE}/projects/{A}/feedback", headers=admin).status_code == 403
    assert on.get(f"{BASE}/me/settings", headers=admin).status_code == 403
    assert on.put(f"{BASE}/me/settings", json={"shownKinds": []}, headers=admin).status_code == 403
    assert (
        on.put(
            f"{BASE}/recommendations/{rid}/feedback", json={"label": "useful"}, headers=admin
        ).status_code
        == 403
    )


def test_settings_start_with_everything_and_a_choice_changes_only_my_list(
    on: TestClient,
) -> None:
    assert on.get(f"{BASE}/me/settings", headers=who(ME)).json() == {
        "shownKinds": ["knowledge", "work"]
    }
    saved = on.put(f"{BASE}/me/settings", json={"shownKinds": ["knowledge"]}, headers=who(ME))
    assert saved.status_code == 200 and saved.json() == {"shownKinds": ["knowledge"]}
    mine = on.get(f"{BASE}/projects/{A}/recommendations", headers=who(ME)).json()["items"]
    assert {i["itemKind"] for i in mine} == {"knowledge"}
    assert on.get(f"{BASE}/me/settings", headers=who(OTHER)).json()["shownKinds"] == [
        "knowledge",
        "work",
    ]


def test_a_settings_body_cannot_name_another_person_or_an_unknown_kind(on: TestClient) -> None:
    for payload in (
        {"shownKinds": ["work"], "actorId": OTHER},
        {"shownKinds": ["people"]},
        {"shownKinds": "work"},
    ):
        assert on.put(f"{BASE}/me/settings", json=payload, headers=who(ME)).status_code == 422
    assert on.get(f"{BASE}/me/settings", headers=who(OTHER)).json()["shownKinds"] == [
        "knowledge",
        "work",
    ]


def test_the_audit_over_the_wire_holds_codes_and_never_the_label_or_the_choice(
    on: TestClient,
) -> None:
    put_feedback(on, rec_id(on), "wrong_info")
    on.put(f"{BASE}/me/settings", json={"shownKinds": ["work"]}, headers=who(ME))
    events = on.get(f"{BASE}/audit", headers=who("admin-demo", "admin")).json()["events"]
    seen = {(e["action"], e["detail"]) for e in events if e["actorRole"] == "member"}
    assert ("submit_feedback", "feedback") in seen and ("edit_settings", "settings") in seen
    text = str(events)
    for word in ("wrong_info", "useful", "not_needed", "knowledge"):
        assert word not in text


# ---- the database stores answer for one member at a time ----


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


NOW = datetime(2026, 11, 17, 9, 0, tzinfo=UTC)


def test_the_feedback_table_never_returns_another_members_answer(session: Session) -> None:
    store = SqlAlchemyTciFeedbackStore(session)
    store.put("member-a", "rec-1", FeedbackLabel.USEFUL, NOW)
    store.put("member-b", "rec-1", FeedbackLabel.WRONG_INFO, NOW)
    assert store.given_by("member-a", ["rec-1"]) == {"rec-1": FeedbackLabel.USEFUL}
    assert store.given_by("member-b", ["rec-1"]) == {"rec-1": FeedbackLabel.WRONG_INFO}
    assert store.given_by("member-c", ["rec-1"]) == {}
    assert store.given_by("member-a", []) == {}


def test_a_later_answer_replaces_the_earlier_one_for_that_member_only(session: Session) -> None:
    store = SqlAlchemyTciFeedbackStore(session)
    store.put("member-a", "rec-1", FeedbackLabel.USEFUL, NOW)
    store.put("member-b", "rec-1", FeedbackLabel.USEFUL, NOW)
    store.put("member-a", "rec-1", FeedbackLabel.NOT_NEEDED, NOW)
    assert store.given_by("member-a", ["rec-1"]) == {"rec-1": FeedbackLabel.NOT_NEEDED}
    assert store.given_by("member-b", ["rec-1"]) == {"rec-1": FeedbackLabel.USEFUL}


def test_removing_an_answer_removes_that_members_row_only(session: Session) -> None:
    store = SqlAlchemyTciFeedbackStore(session)
    store.put("member-a", "rec-1", FeedbackLabel.WRONG_INFO, NOW)
    store.put("member-b", "rec-1", FeedbackLabel.WRONG_INFO, NOW)
    store.remove("member-a", "rec-1")
    store.remove("member-a", "rec-1")
    store.remove("member-c", "rec-9")
    assert store.given_by("member-a", ["rec-1"]) == {}
    assert store.given_by("member-b", ["rec-1"]) == {"rec-1": FeedbackLabel.WRONG_INFO}


def test_removing_all_answers_removes_that_members_rows_only(session: Session) -> None:
    store = SqlAlchemyTciFeedbackStore(session)
    store.put("member-a", "rec-1", FeedbackLabel.USEFUL, NOW)
    store.put("member-a", "rec-2", FeedbackLabel.WRONG_INFO, NOW)
    store.put("member-b", "rec-1", FeedbackLabel.USEFUL, NOW)
    store.remove_all("member-a")
    store.remove_all("member-nobody")
    assert store.given_by("member-a", ["rec-1", "rec-2"]) == {}
    assert store.given_by("member-b", ["rec-1"]) == {"rec-1": FeedbackLabel.USEFUL}


def test_the_retention_period_is_the_provisional_ninety_days() -> None:
    assert RETENTION_DAYS == 90


def test_the_preference_table_keeps_one_choice_per_member(session: Session) -> None:
    store = SqlAlchemyTciPreferenceStore(session)
    assert store.shown_kinds("member-a") is None
    store.put_shown_kinds("member-a", (ItemKind.WORK, ItemKind.KNOWLEDGE), NOW)
    store.put_shown_kinds("member-b", (), NOW)
    store.put_shown_kinds("member-a", (ItemKind.WORK,), NOW)
    assert store.shown_kinds("member-a") == (ItemKind.WORK,)
    assert store.shown_kinds("member-b") == ()
    assert store.shown_kinds("member-c") is None


EXPECTED_OPERATIONS = {
    ("GET", "/me/projects"),
    ("GET", "/me/assets"),
    ("GET", "/projects/{project_id}/brief"),
    ("GET", "/projects/{project_id}/recommendations"),
    ("GET", "/recommendations/{recommendation_id}/explanation"),
    ("GET", "/projects/{project_id}/feedback"),
    ("PUT", "/recommendations/{recommendation_id}/feedback"),
    ("DELETE", "/recommendations/{recommendation_id}/feedback"),
    ("DELETE", "/me/feedback"),
    ("GET", "/me/settings"),
    ("PUT", "/me/settings"),
    ("GET", "/audit"),
    ("GET", "/projects/{project_id}/onboarding"),
    ("PUT", "/projects/{project_id}/onboarding/items/{item_id}"),
    ("PUT", "/projects/{project_id}/onboarding/own-items/{item_id}"),
    ("DELETE", "/projects/{project_id}/onboarding/own-items/{item_id}"),
    ("DELETE", "/projects/{project_id}/onboarding"),
}


def test_the_operations_are_exactly_these_and_include_no_inbox_or_counselling_window(
    on: TestClient,
) -> None:
    paths = on.get("/openapi.json").json()["paths"]
    found = {
        (method.upper(), path.removeprefix(BASE))
        for path, item in paths.items()
        if path.startswith(BASE)
        for method in item
    }
    assert found == EXPECTED_OPERATIONS


# ---- feedback never leaves TCI ----

OWNERS = {
    "tci/",
    "commands/tci_",
    "api/routes/tci.py",
    "infrastructure/persistence/tci.py",
    "infrastructure/persistence/models.py",
}


def test_nothing_outside_tci_reads_or_names_what_members_said() -> None:
    pattern = re.compile(
        r"Tci(?:Feedback|Preference|Onboarding)|tci_feedback|tci_preferences|tci_onboarding"
    )
    users = [
        p.relative_to(APP).as_posix()
        for p in APP.rglob("*.py")
        if "__pycache__" not in p.parts and pattern.search(p.read_text(encoding="utf-8-sig"))
    ]
    assert users
    strangers = [u for u in users if not any(u == o or u.startswith(o) for o in OWNERS)]
    assert strangers == []


def test_no_context_besides_tci_imports_the_feedback_or_preference_modules() -> None:
    for path in APP.rglob("*.py"):
        rel = path.relative_to(APP).as_posix()
        if "__pycache__" in path.parts or any(rel == o or rel.startswith(o) for o in OWNERS):
            continue
        source = path.read_text(encoding="utf-8-sig")
        assert "app.tci.domain.preferences" not in source, rel
        assert "app.tci.application.stores" not in source, rel
