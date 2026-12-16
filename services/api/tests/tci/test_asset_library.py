"""UI-26: the asset library lists only what the member may reuse, in their own projects.

Anything not permitted, not for Team Context, expired, from a revoked or expired source, or from
another project is left out entirely: it is neither listed nor counted.
"""

import json
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.tci.domain.context import asset_library
from app.tci.domain.enums import ReuseRights
from app.tci.domain.fixtures import SYNTHETIC_TCI_V1 as DATA
from app.tci.domain.governance import TciAction, TciRole, is_allowed
from tests.tci.test_api import BASE, make_client, who
from tests.tci.test_service import service

LEFT_OUT = (
    "asset-restricted-deck",  # reuse not permitted
    "asset-draft-agent",  # reuse needs approval
    "asset-old-guide",  # expired
    "asset-no-purpose",  # not for Team Context
    "asset-unknown-rights",  # rights unknown
    "asset-revoked-source",  # its source was revoked
    "asset-b-memo",  # another project
)


def ids(actor: str) -> list[str]:
    return [a.asset_id for a in asset_library(DATA, actor).items]


def test_a_member_sees_the_reusable_assets_of_their_own_project_only() -> None:
    shown = ids("member-demo-01")
    assert "asset-design-template" in shown and "asset-review-checklist" in shown
    assert not set(shown) & set(LEFT_OUT)


def test_every_listed_asset_is_permitted_and_unexpired_with_its_source() -> None:
    library = asset_library(DATA, "member-demo-01")
    assert library.items
    for item in library.items:
        assert item.reuse_status == ReuseRights.PERMITTED.value
        assert item.expires_at is None or item.expires_at >= DATA.as_of
        assert item.evidence.source_ref and item.evidence.version


def test_another_project_and_an_unknown_actor_see_nothing_of_project_a() -> None:
    b_items = asset_library(DATA, "member-demo-04").items
    assert b_items
    assert {a.project_id for a in b_items} == {"project-demo-b"}
    assert ids("nobody") == []


def test_the_order_is_fixed_and_not_by_use() -> None:
    items = asset_library(DATA, "member-demo-01").items
    keys = [(a.project_id, a.kind.value, a.name, a.asset_id) for a in items]
    assert keys == sorted(keys)
    fields = set(type(items[0]).model_fields)
    assert not {"uses", "use_count", "favorite", "popularity", "rank", "owner"} & fields


def test_an_asset_that_expires_is_left_out_from_the_next_day() -> None:
    first = DATA.assets[0]
    data = DATA.model_copy(
        update={"assets": (first.model_copy(update={"valid_until": DATA.as_of}),)}
    )
    [kept] = asset_library(data, "member-demo-01").items
    assert (kept.asset_id, kept.expires_at) == (first.asset_id, DATA.as_of)
    later = data.model_copy(update={"as_of": date.fromordinal(DATA.as_of.toordinal() + 1)})
    assert asset_library(later, "member-demo-01").items == ()


def test_only_a_member_may_read_it_and_the_reading_is_audited() -> None:
    assert is_allowed(TciRole.MEMBER, TciAction.VIEW_ASSETS)
    assert not is_allowed(TciRole.ADMIN, TciAction.VIEW_ASSETS)
    svc, trail = service()
    svc.assets()
    assert [(e.action, e.detail) for e in trail.events] == [
        (TciAction.VIEW_ASSETS, "asset_library")
    ]


@pytest.fixture
def client() -> TestClient:
    return next(make_client())


def test_the_route_answers_for_the_caller_alone(client: TestClient) -> None:
    mine = client.get(f"{BASE}/me/assets", headers=who("member-demo-01"))
    assert mine.status_code == 200
    body = mine.json()
    assert body["dataClass"] == "synthetic"
    text = json.dumps(body, ensure_ascii=False)
    for left_out in LEFT_OUT:
        assert left_out not in text
    assert client.get(f"{BASE}/me/assets", headers=who("admin-1", "admin")).status_code == 403
    assert client.get(f"{BASE}/me/assets").status_code == 401


def test_without_the_flag_there_is_no_route() -> None:
    off = next(make_client(tci=False))
    assert off.get(f"{BASE}/me/assets", headers=who()).status_code == 404
