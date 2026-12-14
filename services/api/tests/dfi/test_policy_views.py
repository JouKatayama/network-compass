"""UI-21: the rules and the delegation ledger, read-only, and never more than they are."""

from collections.abc import Iterator
from datetime import UTC, date, datetime

import pytest
from fastapi.testclient import TestClient

from app.dfi.application.policy_views import (
    DelegationStanding,
    RuleStanding,
    delegation_list,
    policy_view,
)
from app.dfi.domain.delegation import Delegation
from app.dfi.domain.enums import JudgmentLevel, RiskFlag
from app.dfi.domain.fixtures import (
    SYNTHETIC_COPY_V1,
    SYNTHETIC_DELEGATIONS_V1,
    SYNTHETIC_POLICY_V1,
)
from app.dfi.domain.governance import DfiAction, DfiRole, is_allowed
from app.dfi.domain.policy import PolicyRule, PolicySet
from tests.dfi.test_api import BASE, make_client, who

TODAY = date(2026, 12, 11)
NOW = datetime(2026, 12, 11, 9, tzinfo=UTC)
SRC = SYNTHETIC_COPY_V1.source


@pytest.fixture
def client() -> Iterator[TestClient]:
    yield from make_client()


# ---- the view of the rules ----


def test_the_view_lists_every_rule_with_its_level_owner_and_standing() -> None:
    view = policy_view(SYNTHETIC_POLICY_V1, TODAY, SRC)
    assert view.policy_version == "dfi-policy-v1"
    assert {r.rule_id for r in view.rules} == {r.rule_id for r in SYNTHETIC_POLICY_V1.rules}
    assert all(r.standing is RuleStanding.IN_FORCE for r in view.rules)
    l3 = next(r for r in view.rules if r.rule_id == "synthetic-policy-l3-01")
    assert (l3.level, l3.owner_role, l3.escalation_owner_role) == (
        JudgmentLevel.L3,
        "pl",
        "sponsor",
    )
    assert l3.confirm_conditions == ("利用条件を確認すること",)


def test_the_formal_route_is_l4_and_cannot_be_delegated_and_any_risk_flag_leads_to_it() -> None:
    view = policy_view(SYNTHETIC_POLICY_V1, TODAY, SRC)
    assert view.formal_route.level is JudgmentLevel.L4
    assert view.formal_route.delegable is False
    assert view.formal_route.rule_id == SYNTHETIC_POLICY_V1.formal_gate_rule_id
    assert set(view.formal_route.triggers) == set(RiskFlag)
    assert all(r.delegable for r in view.rules)


def test_a_rule_at_l4_is_listed_as_not_delegable_and_the_others_as_delegable() -> None:
    policy = PolicySet(
        version="v",
        formal_gate_rule_id="gate",
        rules=(
            PolicyRule(
                rule_id="formal", decision_type="contract_terms", level=JudgmentLevel.L4,
                valid_from=date(2026, 1, 1),
            ),
            PolicyRule(
                rule_id="peer", decision_type="doc", level=JudgmentLevel.L2,
                owner_role="peer_reviewer", valid_from=date(2026, 1, 1),
            ),
        ),
    )  # fmt: skip
    delegable = {r.rule_id: r.delegable for r in policy_view(policy, TODAY, SRC).rules}
    assert delegable == {"formal": False, "peer": True}


def test_a_rule_not_yet_in_force_or_already_ended_says_so() -> None:
    policy = PolicySet(
        version="v",
        formal_gate_rule_id="gate",
        rules=(
            PolicyRule(
                rule_id="future", decision_type="a", level=JudgmentLevel.L2,
                owner_role="peer_reviewer", valid_from=date(2027, 1, 1),
            ),
            PolicyRule(
                rule_id="past", decision_type="b", level=JudgmentLevel.L2,
                owner_role="peer_reviewer", valid_from=date(2025, 1, 1),
                valid_until=date(2025, 12, 31),
            ),
        ),
    )  # fmt: skip
    standing = {r.rule_id: r.standing for r in policy_view(policy, TODAY, SRC).rules}
    assert standing == {"future": RuleStanding.NOT_YET, "past": RuleStanding.ENDED}


def test_two_rules_in_force_that_disagree_are_shown_as_needing_review_not_as_the_lowest() -> None:
    policy = PolicySet(
        version="v",
        formal_gate_rule_id="gate",
        rules=(
            PolicyRule(
                rule_id="r1", decision_type="same", level=JudgmentLevel.L1,
                owner_role="requester", valid_from=date(2026, 1, 1),
            ),
            PolicyRule(
                rule_id="r2", decision_type="same", level=JudgmentLevel.L3,
                owner_role="pl", valid_from=date(2026, 1, 1),
            ),
            PolicyRule(
                rule_id="r3", decision_type="fine", level=JudgmentLevel.L2,
                owner_role="peer_reviewer", valid_from=date(2026, 1, 1),
            ),
        ),
    )  # fmt: skip
    assert policy_view(policy, TODAY, SRC).needs_review == ("same",)
    assert policy_view(SYNTHETIC_POLICY_V1, TODAY, SRC).needs_review == ()


def test_the_view_carries_no_person_only_roles() -> None:
    text = policy_view(SYNTHETIC_POLICY_V1, TODAY, SRC).model_dump_json()
    for needle in ("m-requester", "m-pl", "demo-peer-reviewer"):
        assert needle not in text


# ---- the delegation ledger ----


def _delegation(**changes: object) -> Delegation:
    base: dict[str, object] = {
        "delegation_id": "d1",
        "delegator_role": "pl",
        "delegate_ref": "demo-peer-reviewer",
        "project_ref": "project-demo-a",
        "max_level": JudgmentLevel.L3,
        "valid_from": datetime(2026, 11, 1, tzinfo=UTC),
        "valid_until": datetime(2027, 1, 1, tzinfo=UTC),
        "basis": "合成の根拠",
    }
    return Delegation.model_validate({**base, **changes})


@pytest.mark.parametrize(
    ("changes", "standing"),
    [
        ({}, DelegationStanding.ACTIVE),
        (
            {
                "valid_from": datetime(2027, 6, 1, tzinfo=UTC),
                "valid_until": datetime(2027, 7, 1, tzinfo=UTC),
            },
            DelegationStanding.NOT_STARTED,
        ),
        ({"valid_until": datetime(2026, 12, 1, tzinfo=UTC)}, DelegationStanding.ENDED),
        ({"revoked": True}, DelegationStanding.REVOKED),
    ],
)  # fmt: skip
def test_a_delegation_shows_whether_it_is_in_effect_right_now(
    changes: dict[str, object], standing: DelegationStanding
) -> None:
    shown = delegation_list((_delegation(**changes),), NOW, SRC).delegations[0]
    assert shown.standing is standing


def test_a_delegation_can_never_cover_the_formal_route() -> None:
    with pytest.raises(ValueError):
        _delegation(max_level=JudgmentLevel.L4)
    assert all(d.max_level is not JudgmentLevel.L4 for d in SYNTHETIC_DELEGATIONS_V1)


# ---- who may read ----


def test_everyone_who_uses_the_tool_reads_the_rules_but_an_admin_does_not() -> None:
    for role in (DfiRole.MEMBER, DfiRole.PL, DfiRole.PEER_REVIEWER, DfiRole.SPONSOR):
        assert is_allowed(role, DfiAction.VIEW_POLICY)
    assert not is_allowed(DfiRole.ADMIN, DfiAction.VIEW_POLICY)


def test_only_those_who_review_read_the_delegation_ledger() -> None:
    for role in (DfiRole.PL, DfiRole.PEER_REVIEWER, DfiRole.SPONSOR):
        assert is_allowed(role, DfiAction.VIEW_DELEGATIONS)
    for role in (DfiRole.MEMBER, DfiRole.ADMIN):
        assert not is_allowed(role, DfiAction.VIEW_DELEGATIONS)


def test_the_admin_still_has_only_the_audit() -> None:
    from app.dfi.domain.governance import PERMISSIONS

    assert PERMISSIONS[DfiRole.ADMIN] == {DfiAction.VIEW_AUDIT}


# ---- over the wire ----


def test_the_policy_over_the_wire_has_the_shape_the_screen_reads(client: TestClient) -> None:
    r = client.get(f"{BASE}/policies", headers=who("member", "m-requester"))
    assert r.status_code == 200
    body = r.json()
    assert body["policyVersion"] == "dfi-policy-v1"
    assert body["formalRoute"]["delegable"] is False
    assert body["dataClass"] == "synthetic" and body["mode"] == "shadow"
    assert {"ruleId", "level", "ownerRole", "standing", "delegable"} <= set(body["rules"][0])


def test_the_delegations_over_the_wire_for_a_reviewer(client: TestClient) -> None:
    r = client.get(f"{BASE}/delegations", headers=who("pl", "m-pl"))
    assert r.status_code == 200
    items = r.json()["delegations"]
    assert [i["delegationId"] for i in items] == ["del-demo-1"]
    assert items[0]["standing"] == "active" and items[0]["maxLevel"] == "l3"


def test_a_member_cannot_read_the_ledger_and_an_admin_cannot_read_either(
    client: TestClient,
) -> None:
    assert client.get(f"{BASE}/delegations", headers=who("member", "m")).status_code == 403
    for url in ("policies", "delegations"):
        assert client.get(f"{BASE}/{url}", headers=who("admin", "a")).status_code == 403


def test_nothing_can_be_written_to_the_policy_or_the_ledger(client: TestClient) -> None:
    for url in ("policies", "delegations"):
        for method in ("post", "put", "patch", "delete"):
            response = client.request(
                method.upper(), f"{BASE}/{url}", json={}, headers=who("pl", "m-pl")
            )
            assert response.status_code == 405, (method, url)
    paths = client.get("/openapi.json").json()["paths"]
    for url in ("policies", "delegations"):
        assert set(paths[f"{BASE}/{url}"]) == {"get"}


def test_no_identity_no_answer_and_the_routes_are_absent_when_the_flag_is_off() -> None:
    on = next(make_client())
    assert on.get(f"{BASE}/policies").status_code == 401
    off = next(make_client(dfi=False))
    for url in ("policies", "delegations"):
        assert off.get(f"{BASE}/{url}", headers=who("pl", "m-pl")).status_code == 404


def test_each_read_and_each_refusal_is_audited_with_codes_only(client: TestClient) -> None:
    client.get(f"{BASE}/policies", headers=who("member", "m-requester"))
    client.get(f"{BASE}/delegations", headers=who("member", "m-requester"))
    client.get(f"{BASE}/delegations", headers=who("pl", "m-pl"))
    events = client.get(f"{BASE}/audit", headers=who("admin", "a")).json()["events"]
    seen = {(e["action"], e["outcome"], e["detail"]) for e in events if e["actorId"] != "a"}
    assert seen == {
        ("view_policy", "allowed", "policy"),
        ("view_delegations", "denied", "delegations"),
        ("view_delegations", "allowed", "delegations"),
    }
    text = str(events)
    for needle in ("合成の根拠", "PL 不在期間", "demo-peer-reviewer", "project-demo-a"):
        assert needle not in text
