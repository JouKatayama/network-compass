"""ADR-021 S-3b: the rules and the ledger are a read-only copy with a named source and a version."""

import io
import json
from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.commands import dfi_policy_copy
from app.dfi.application.policy_copy_loader import (
    MAX_BYTES,
    PolicyCopyError,
    load_policy_copy,
    parse_policy_copy,
)
from app.dfi.domain.fixtures import SYNTHETIC_COPY_V1
from app.infrastructure.database import Base
from app.main import create_app
from app.settings import ApiEnvironment, ApiSettings
from tests.dfi.test_api import BASE, body, make_client, who

SENTINEL = "SENTINEL-FILE-TEXT-9731"


def _doc(**changes: Any) -> dict[str, Any]:
    doc: dict[str, Any] = {
        "source": {
            "sourceLabel": "合成の権限表（試験用）",
            "sourceVersion": "copy-2",
            "sourceUpdatedOn": "2026-12-01",
            "copiedOn": "2026-12-05",
            "dataClass": "synthetic",
        },
        "policy": {
            "version": "dfi-policy-copy-2",
            "formalGateRuleId": "copy-gate",
            "rules": [
                {
                    "ruleId": "copy-l2-01",
                    "decisionType": "peer_design_review",
                    "level": "l2",
                    "ownerRole": "peer_reviewer",
                    "validFrom": "2026-01-01",
                }
            ],
        },
        "delegations": [],
    }
    doc.update(changes)
    return doc


def _bytes(doc: dict[str, Any]) -> bytes:
    return json.dumps(doc, ensure_ascii=False).encode()


def _write(tmp_path: Path, doc: dict[str, Any]) -> Path:
    path = tmp_path / "copy.json"
    path.write_bytes(_bytes(doc))
    return path


def _client_with_file(path: Path) -> Generator[TestClient]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    app = create_app(
        settings=ApiSettings(environment=ApiEnvironment.TEST, dfi=True, dfi_policy_file=str(path)),
        session_factory=sessionmaker(engine, expire_on_commit=False),
    )
    with TestClient(app) as client:
        yield client
    engine.dispose()


# ---- reading a copy ----


def test_a_valid_file_is_read_with_its_source_and_version() -> None:
    copy = parse_policy_copy(_bytes(_doc()))
    assert copy.source.source_version == "copy-2"
    assert str(copy.source.source_updated_on) == "2026-12-01"
    assert copy.policy.version == "dfi-policy-copy-2"
    assert len(copy.policy.rules) == 1


def test_the_synthetic_copy_says_it_is_not_a_copy_of_a_real_record() -> None:
    assert "合成" in SYNTHETIC_COPY_V1.source.source_label
    assert SYNTHETIC_COPY_V1.source.data_class == "synthetic"


@pytest.mark.parametrize(
    "change",
    [
        {"source": {**_doc()["source"], "dataClass": "real"}},
        {"source": {**_doc()["source"], "copiedOn": "2026-11-30"}},  # before it was updated
        {"source": {**_doc()["source"], "extra": "x"}},
        {"extra": "x"},
        {"delegations": [{"delegationId": "d"}]},
    ],
)
def test_a_file_that_is_wrong_is_refused(change: dict[str, Any]) -> None:
    with pytest.raises(PolicyCopyError):
        parse_policy_copy(_bytes(_doc(**change)))


def test_a_delegation_to_the_formal_route_is_refused() -> None:
    delegation = {
        "delegationId": "d-1",
        "delegatorRole": "pl",
        "delegateRef": "someone",
        "projectRef": "project-demo-a",
        "maxLevel": "l4",
        "validFrom": "2026-11-01T00:00:00+00:00",
        "validUntil": "2027-11-01T00:00:00+00:00",
        "basis": "x",
    }
    with pytest.raises(PolicyCopyError):
        parse_policy_copy(_bytes(_doc(delegations=[delegation])))
    ok = {**delegation, "maxLevel": "l3"}
    assert len(parse_policy_copy(_bytes(_doc(delegations=[ok]))).delegations) == 1
    with pytest.raises(PolicyCopyError):  # the same id twice
        parse_policy_copy(_bytes(_doc(delegations=[ok, ok])))


def test_a_rule_that_breaks_the_policy_models_is_refused() -> None:
    bad = _doc()
    bad["policy"]["rules"][0]["ownerRole"] = None  # levels 1-3 need an owner
    with pytest.raises(PolicyCopyError):
        parse_policy_copy(_bytes(bad))


def test_not_json_too_large_or_missing_are_refused(tmp_path: Path) -> None:
    for raw in (b"not json", b"\xff\xfe", b"[]", b"{}"):
        with pytest.raises(PolicyCopyError):
            parse_policy_copy(raw)
    with pytest.raises(PolicyCopyError):
        parse_policy_copy(b" " * (MAX_BYTES + 1))
    with pytest.raises(PolicyCopyError):
        load_policy_copy(tmp_path / "missing.json")


def test_a_refusal_names_where_not_what_the_file_said() -> None:
    doc = _doc()
    doc["policy"]["rules"][0]["decisionType"] = SENTINEL * 20  # too long for an identifier
    doc["source"]["sourceLabel"] = ""
    with pytest.raises(PolicyCopyError) as error:
        parse_policy_copy(_bytes(doc))
    assert SENTINEL not in str(error.value)
    assert "sourceLabel" in str(error.value)


# ---- the API serves the copy it was given ----


def test_the_api_shows_the_synthetic_copy_when_no_file_is_set() -> None:
    client = next(make_client())
    data = client.get(f"{BASE}/policies", headers=who("pl", "m-pl")).json()
    assert data["source"]["sourceVersion"] == "synthetic-v1"
    assert data["source"]["dataClass"] == "synthetic"
    delegations = client.get(f"{BASE}/delegations", headers=who("pl", "m-pl")).json()
    assert delegations["source"]["sourceVersion"] == "synthetic-v1"


def _l3_doc() -> dict[str, Any]:
    doc = _doc()
    doc["policy"]["rules"] = [
        {
            "ruleId": "copy-l3-01",
            "decisionType": "verification_scope_change",
            "level": "l3",
            "ownerRole": "pl",
            "validFrom": "2026-01-01",
        }
    ]
    doc["delegations"] = [
        {
            "delegationId": "copy-del-1",
            "delegatorRole": "pl",
            "delegateRef": "copy-delegate",
            "projectRef": "project-demo-a",
            "maxLevel": "l3",
            "validFrom": "2026-01-01T00:00:00+00:00",
            "validUntil": "2099-01-01T00:00:00+00:00",
            "basis": "試験用の代理",
        }
    ]
    return doc


def _submit(client: TestClient, decision_type: str) -> str:
    member = who("member", "m-requester")
    created = client.post(f"{BASE}/requests", headers=member, json=body(decision_type))
    request_id: str = created.json()["request"]["requestId"]
    assert client.post(f"{BASE}/requests/{request_id}/submit", headers=member).status_code == 200
    return request_id


def test_the_api_serves_the_file_and_not_the_built_in_rules(tmp_path: Path) -> None:
    gen = _client_with_file(_write(tmp_path, _doc()))
    try:
        client = next(gen)
        headers = who("pl", "m-pl")
        policies = client.get(f"{BASE}/policies", headers=headers).json()
        assert policies["policyVersion"] == "dfi-policy-copy-2"
        assert [r["ruleId"] for r in policies["rules"]] == ["copy-l2-01"]
        assert policies["source"]["sourceVersion"] == "copy-2"
        assert policies["source"]["sourceUpdatedOn"] == "2026-12-01"
        assert client.get(f"{BASE}/delegations", headers=headers).json()["delegations"] == []
        # the built-in rules would give l3; the copy has no rule for it, so a person must review
        request_id = _submit(client, "verification_scope_change")
        view = client.get(
            f"{BASE}/requests/{request_id}", headers=who("member", "m-requester")
        ).json()
        assert view["request"]["classification"]["state"] == "needs_policy_review"
    finally:
        gen.close()


def test_the_decisions_use_the_delegations_of_the_copy_and_not_the_built_in_ones(
    tmp_path: Path,
) -> None:
    gen = _client_with_file(_write(tmp_path, _l3_doc()))
    try:
        client = next(gen)
        request_id = _submit(client, "verification_scope_change")
        copy_delegate = client.get(
            f"{BASE}/requests/{request_id}", headers=who("peer_reviewer", "copy-delegate")
        ).json()
        assert (copy_delegate["canReview"], copy_delegate["viaDelegation"]) == (True, "copy-del-1")
        # the built-in ledger's delegate has no standing under this copy
        refused = client.get(
            f"{BASE}/requests/{request_id}", headers=who("peer_reviewer", "demo-peer-reviewer")
        )
        assert refused.status_code == 404
    finally:
        gen.close()


def test_no_route_can_change_a_rule_or_a_delegation() -> None:
    client = next(make_client())
    headers = who("pl", "m-pl")
    for path in ("/policies", "/delegations"):
        for method in ("post", "put", "patch", "delete"):
            assert getattr(client, method)(f"{BASE}{path}", headers=headers).status_code in (
                404,
                405,
            )


def test_a_bad_file_stops_the_start_and_there_is_no_silent_fallback(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_bytes(b"{}")
    with pytest.raises(PolicyCopyError):
        next(_client_with_file(bad))
    with pytest.raises(PolicyCopyError):
        next(_client_with_file(tmp_path / "missing.json"))


def test_a_file_is_not_read_when_the_dfi_routes_are_off(tmp_path: Path) -> None:
    app = create_app(
        settings=ApiSettings(
            environment=ApiEnvironment.TEST,
            dfi=False,
            dfi_policy_file=str(tmp_path / "missing.json"),
        ),
        session_factory=sessionmaker(create_engine("sqlite+pysqlite:///:memory:")),
    )
    assert not hasattr(app.state, "dfi_policy_copy")


# ---- the check command ----


def _run(*argv: str) -> tuple[int, str]:
    out = io.StringIO()
    code = dfi_policy_copy.run(argv, out=out)
    return code, out.getvalue()


def test_the_command_reports_version_dates_and_counts_and_changes_nothing(tmp_path: Path) -> None:
    path = _write(tmp_path, _doc())
    before = path.read_bytes()
    code, text = _run("check", str(path))
    assert code == 0
    assert "copy-2" in text and "2026-12-01" in text and "2026-12-05" in text
    assert "1 rules" in text and "0 delegations" in text
    assert path.read_bytes() == before


def test_the_command_refuses_a_bad_file_without_echoing_it(tmp_path: Path) -> None:
    doc = _doc()
    doc["policy"]["rules"][0]["note"] = SENTINEL  # an unknown field
    code, text = _run("check", str(_write(tmp_path, doc)))
    assert code == 2
    assert text.startswith("refused:")
    assert SENTINEL not in text
    code, text = _run("check", str(tmp_path / "missing.json"))
    assert code == 2 and "cannot be read" in text
