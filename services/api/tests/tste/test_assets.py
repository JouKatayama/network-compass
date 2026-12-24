"""ADR-013 slice 3: reusable assets. Advisory only, and never leaked when not permitted."""

import json
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.tste.application.catalog import DISTRIBUTED_TEAM
from app.tste.domain.assets import (
    AssetAvailability,
    availability,
    blocked_ref,
    is_visible,
)
from app.tste.domain.dataset import TsteDataset
from app.tste.domain.enums import AssetKind, Purpose, ReuseRights
from app.tste.domain.generate import generate_scenarios
from app.tste.domain.io import dataset_from_json, dataset_to_json
from app.tste.domain.models import AssetRef
from app.tste.domain.reason_codes import ReasonCode
from app.tste.domain.replan import EventType, ReplanEvent, apply_events
from app.tste.domain.scenario import (
    InterventionKind,
    InterventionStatus,
    Scenario,
    ScenarioPurpose,
)
from app.tste.fixtures.demo import AS_OF, CUSTOMER, KNOWLEDGE, REQUIREMENTS, build_five_person_demo
from tests.tste.test_decisions import BASE, audit, role
from tests.tste.test_realign import api_s6, new_run, off_client, on_client

__all__ = ["off_client", "on_client"]

DEMO = build_five_person_demo()
RESTRICTED = "asset-restricted-proposal"
SECRETS = ("顧客X向け提案書", "別案件チーム", RESTRICTED, "再利用不可")


def asset(**fields: Any) -> AssetRef:
    base: dict[str, Any] = {
        "asset_id": "asset-x",
        "name": "テスト資産",
        "kind": AssetKind.TEMPLATE,
        "capability_ids": (KNOWLEDGE,),
        "owner_ref": "テスト所有者",
        "reuse_rights": ReuseRights.PERMITTED,
        "approved_at": AS_OF - timedelta(days=30),
    }
    return AssetRef(**{**base, **fields})


def s6_with(assets: tuple[AssetRef, ...]) -> Scenario:
    dataset = DEMO.model_copy(update={"assets": assets})
    run = generate_scenarios(dataset, AS_OF, None, current_team=DISTRIBUTED_TEAM, realign=True)
    return next(s for s in run.scenarios if ScenarioPurpose.REALIGN in s.purposes)


def asset_items(scenario: Scenario) -> list[Any]:
    kinds = (InterventionKind.APPROVED_AGENT, InterventionKind.ASSET_REUSE)
    return [i for i in scenario.interventions if i.kind in kinds]


# ---- when an asset may be used ----


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ({}, AssetAvailability.USABLE),
        ({"approved_at": None}, AssetAvailability.PENDING_CONFIRMATION),
        ({"approved_at": AS_OF + timedelta(days=1)}, AssetAvailability.PENDING_CONFIRMATION),
        ({"approved_at": AS_OF}, AssetAvailability.USABLE),
        ({"reuse_rights": ReuseRights.REQUIRES_APPROVAL}, AssetAvailability.REQUIRES_APPROVAL),
        ({"reuse_rights": ReuseRights.UNKNOWN}, AssetAvailability.PENDING_CONFIRMATION),
        ({"reuse_rights": ReuseRights.NOT_PERMITTED}, AssetAvailability.BLOCKED),
        ({"expires_at": AS_OF - timedelta(days=1)}, AssetAvailability.BLOCKED),
        ({"expires_at": AS_OF}, AssetAvailability.USABLE),
        ({"allowed_purposes": (Purpose.GROWTH_SUPPORT,)}, AssetAvailability.BLOCKED),
    ],
)
def test_an_asset_is_usable_only_when_permitted_approved_unexpired_and_for_this_purpose(
    fields: dict[str, Any], expected: AssetAvailability
) -> None:
    assert availability(asset(**fields), AS_OF) is expected


def test_unknown_is_never_read_as_permitted() -> None:
    for rights in ReuseRights:
        if rights is not ReuseRights.PERMITTED:
            assert availability(asset(reuse_rights=rights), AS_OF) is not AssetAvailability.USABLE


def test_only_blocked_assets_are_invisible() -> None:
    assert is_visible(asset(), AS_OF)
    assert is_visible(asset(reuse_rights=ReuseRights.UNKNOWN), AS_OF)
    assert not is_visible(asset(reuse_rights=ReuseRights.NOT_PERMITTED), AS_OF)


def test_the_anonymous_reference_is_stable_and_does_not_contain_the_id() -> None:
    ref = blocked_ref(RESTRICTED)
    assert ref == blocked_ref(RESTRICTED) != blocked_ref("other")
    assert RESTRICTED not in ref and ref.startswith("asset-ref-")


# ---- the dataset ----


def test_asset_ids_must_be_unique() -> None:
    payload = {**DEMO.model_dump(), "assets": [asset().model_dump(), asset().model_dump()]}
    with pytest.raises(ValueError, match="duplicate asset_id"):
        TsteDataset.model_validate(payload)


@pytest.mark.parametrize(
    "fields",
    [
        {"capability_ids": ()},
        {"capability_ids": ("lowercase",)},
        {"approved_at": date(2027, 1, 1), "expires_at": date(2026, 1, 1)},
        {"name": ""},
    ],
)
def test_invalid_assets_are_rejected(fields: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        asset(**fields)


def test_assets_survive_a_json_round_trip() -> None:
    assert dataset_from_json(dataset_to_json(DEMO)).assets == DEMO.assets
    assert len(DEMO.assets) == 4


# ---- S6 uses assets as help, never as qualification ----


def test_s6_proposes_reuse_for_skills_that_are_not_yet_fully_shown() -> None:
    items = {i.summary.split(" を")[0]: i for i in asset_items(s6_with(DEMO.assets))}
    assert set(items) == {
        "ナレッジ移転テンプレート（架空）",
        "Wiki 整理 Agent（架空）",
        "顧客調整ドラフト Agent（架空）",
    }
    template = items["ナレッジ移転テンプレート（架空）"]
    assert template.kind is InterventionKind.ASSET_REUSE
    assert template.status is InterventionStatus.PROPOSED
    for name in ("Wiki 整理 Agent（架空）", "顧客調整ドラフト Agent（架空）"):
        assert items[name].kind is InterventionKind.APPROVED_AGENT
        assert items[name].status is InterventionStatus.PENDING_APPROVAL
        assert "下書きのみ" in items[name].summary and "レビュー" in items[name].summary


def test_an_asset_never_makes_a_constraint_pass() -> None:
    with_assets, without = s6_with(DEMO.assets), s6_with(())
    assert with_assets.evaluation == without.evaluation
    assert with_assets.metrics == without.metrics
    assert with_assets.proposal == without.proposal


def test_a_skill_that_is_already_confirmed_needs_no_asset() -> None:
    helper = asset(asset_id="asset-req", capability_ids=(REQUIREMENTS,))
    assert not [i for i in asset_items(s6_with((helper,))) if "テスト資産" in i.summary]


def test_pending_assets_are_flagged_as_unconfirmed_in_the_explanation() -> None:
    uncertainties = " ".join(s6_with(DEMO.assets).explanation.uncertainties)
    assert "Wiki 整理 Agent（架空） の再利用権限が未確認" in uncertainties
    assert "承認前は使えません" in uncertainties


def test_an_expired_asset_is_blocked_not_proposed() -> None:
    expired = asset(asset_id="asset-old", expires_at=AS_OF - timedelta(days=1))
    scenario = s6_with((expired,))
    assert not asset_items(scenario)
    assert [b.ref for b in scenario.blocked_assets] == [blocked_ref("asset-old")]


# ---- what must never be shown (PROS-AT-17) ----


def test_a_blocked_asset_appears_only_as_an_anonymous_reference_and_a_code() -> None:
    scenario = s6_with(DEMO.assets)
    (blocked,) = scenario.blocked_assets
    assert blocked.ref == blocked_ref(RESTRICTED)
    assert blocked.reason_code is ReasonCode.ASSET_NOT_PERMITTED
    text = scenario.model_dump_json()
    assert not [s for s in SECRETS if s in text]
    assert "ASSET_NOT_PERMITTED" in " ".join(scenario.explanation.uncertainties)


def test_nothing_about_a_blocked_asset_is_in_the_api_the_export_or_the_audit(
    on_client: TestClient,
) -> None:
    body = new_run(on_client)
    run_id = body["runId"]
    pages: list[str] = [json.dumps(body, ensure_ascii=False)]
    pages.append(on_client.get(f"{BASE}/scenarios/{run_id}", headers=role("pl")).text)
    pages.append(
        on_client.get(f"{BASE}/datasets/demo-five/export?format=json", headers=role("pl")).text
    )
    recompute = on_client.post(
        f"{BASE}/scenarios/{run_id}/recompute",
        json={"events": [{"eventType": "member_unavailable", "personId": "p-d"}]},
        headers=role("pl"),
    )
    pages.append(recompute.text)
    pages.append(json.dumps(audit(on_client), ensure_ascii=False))
    for page in pages:
        assert not [s for s in SECRETS if s in page]
    assert "asset-ref-" in pages[0]


def test_the_export_carries_only_assets_that_may_leave() -> None:
    from app.tste.application.scenario_service import ScenarioService

    class Nothing:
        def save(self, *_: Any) -> None: ...

    service = ScenarioService(Nothing())  # type: ignore[arg-type]
    _, text = service.export("demo-five", "json")
    exported = json.loads(text)["assets"]
    assert [a["assetId"] if "assetId" in a else a["asset_id"] for a in exported] == [
        "asset-km-template"
    ]


def test_the_run_names_only_assets_that_may_be_named(on_client: TestClient) -> None:
    body = new_run(on_client)
    assert {a["assetId"] for a in body["assets"]} == {
        "asset-km-template",
        "asset-wiki-agent",
        "asset-customer-agent",
    }
    assert all(set(a) == {"assetId", "name", "kind"} for a in body["assets"])


def test_a_blocked_asset_is_refused_like_one_that_does_not_exist(on_client: TestClient) -> None:
    run_id = new_run(on_client)["runId"]
    replies = []
    for asset_id in (RESTRICTED, "asset-nope"):
        reply = on_client.post(
            f"{BASE}/scenarios/{run_id}/recompute",
            json={"events": [{"eventType": "asset_reuse_permission_missing", "assetId": asset_id}]},
            headers=role("pl"),
        )
        replies.append((reply.status_code, reply.json()["error"]["code"]))
    assert replies[0] == replies[1] and replies[0][0] == 422


# ---- what-if: asset_reuse_permission_missing ----


def event(asset_id: str | None) -> ReplanEvent:
    return ReplanEvent(event_type=EventType.ASSET_REUSE_PERMISSION_MISSING, asset_id=asset_id)


def test_the_event_needs_an_asset() -> None:
    with pytest.raises(ValueError):
        ReplanEvent(event_type=EventType.ASSET_REUSE_PERMISSION_MISSING)


def test_losing_the_permission_drops_the_asset_to_unconfirmed_and_nothing_else() -> None:
    after = apply_events(DEMO, (event("asset-km-template"),), AS_OF)
    changed = [
        (b.asset_id, a.reuse_rights)
        for a, b in zip(after.assets, DEMO.assets, strict=True)
        if a != b
    ]
    assert changed == [("asset-km-template", ReuseRights.UNKNOWN)]
    run = generate_scenarios(after, AS_OF, None, current_team=DISTRIBUTED_TEAM, realign=True)
    s6 = next(s for s in run.scenarios if ScenarioPurpose.REALIGN in s.purposes)
    template = next(i for i in asset_items(s6) if "ナレッジ移転テンプレート" in i.summary)
    assert template.status is InterventionStatus.PENDING_APPROVAL


def test_the_event_changes_the_scenario_and_is_explained(on_client: TestClient) -> None:
    body = new_run(on_client)
    result = on_client.post(
        f"{BASE}/scenarios/{body['runId']}/recompute",
        json={
            "events": [
                {"eventType": "asset_reuse_permission_missing", "assetId": "asset-km-template"}
            ]
        },
        headers=role("pl"),
    )
    assert result.status_code == 201
    data = result.json()
    assert any(
        "ナレッジ移転テンプレート" in r and "確認できなくなった" in r
        for r in data["impact"]["reasons"]
    )
    after_s6, before_s6 = api_s6(data["after"]), api_s6(body)
    assert after_s6 is not None and before_s6 is not None
    assert after_s6["scenarioId"] != before_s6["scenarioId"]
    change = next(c for c in data["diff"]["purposes"] if c["purpose"] == "realign")
    assert change["status"] == "changed"


# ---- reproducibility ----


def test_s6_with_assets_is_reproducible() -> None:
    assert s6_with(DEMO.assets) == s6_with(DEMO.assets)
    assert s6_with(DEMO.assets).scenario_id != s6_with(()).scenario_id


def test_customer_skill_assets_are_matched_to_the_customer_role() -> None:
    items = asset_items(s6_with(DEMO.assets))
    customer = next(i for i in items if "顧客調整ドラフト" in i.summary)
    assert customer.role_id == "role-customer" and CUSTOMER in customer.summary
