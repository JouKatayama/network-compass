"""The TSTE and DFI gates with a verified identity (ADR-016 acceptance)."""

from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth.pseudonym import pseudonymize
from app.infrastructure.database import Base
from app.infrastructure.persistence.models import TsteIdentityLinkRecord
from app.main import create_app
from app.settings import ApiEnvironment, ApiSettings
from tests.auth.idp import (
    ISSUER,
    PSEUDONYM_KEY,
    HmacTestVerifier,
    authenticator,
    bearer,
    claims,
    token,
)

TSTE = "/api/v1/tste"
DFI = "/api/v1/dfi"
DS = "demo-five"
GROUPS = "grp-pl=pl,grp-staff=staffing,grp-member=member,grp-admin=admin"
DFI_GROUPS = "grp-member=member,grp-pl=pl,grp-peer=peer_reviewer,grp-admin=admin"
FAR_FUTURE = 4_102_444_800  # 2100-01-01: the real clock decides expiry in these tests


def settings(**changes: Any) -> ApiSettings:
    base: dict[str, Any] = {
        "environment": ApiEnvironment.TEST,
        "dfi": True,
        "tste_auth": "oidc",
        "dfi_auth": "oidc",
        "oidc_issuer": ISSUER,
        "oidc_audience": "network-compass",
        "oidc_algorithms": ("HS256",),
        "tste_role_map": tuple(tuple(e.split("=")) for e in GROUPS.split(",")),
        "dfi_role_map": tuple(tuple(e.split("=")) for e in DFI_GROUPS.split(",")),
    }
    return ApiSettings(**{**base, **changes})


class Rig:
    def __init__(self, client: TestClient, session_factory: sessionmaker[Session]) -> None:
        self.client = client
        self.sessions = session_factory

    def link(self, sub: str, person: str) -> None:
        actor = pseudonymize(PSEUDONYM_KEY, ISSUER, sub)
        with self.sessions() as session:
            session.add(
                TsteIdentityLinkRecord(
                    actor_id=actor, person_id=person, created_at=datetime.now(UTC)
                )
            )
            session.commit()


def make(app_settings: ApiSettings | None = None, with_auth: bool = True) -> Iterator[Rig]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    app = create_app(
        settings=app_settings or settings(),
        session_factory=factory,
        authenticator=authenticator(now=datetime.now(UTC)) if with_auth else None,
    )
    with TestClient(app) as client:
        yield Rig(client, factory)
    engine.dispose()


@pytest.fixture
def rig() -> Iterator[Rig]:
    yield from make()


def tok(groups: list[str], sub: str = "employee-1") -> dict[str, str]:
    return bearer(token(claims(groups=groups, sub=sub, exp=FAR_FUTURE, iat=None or 0)))


# ---- TSTE ----


def test_without_a_token_nothing_is_allowed_whatever_the_headers_claim(rig: Rig) -> None:
    for headers in ({}, {"X-TSTE-Role": "admin"}, {"X-TSTE-Role": "pl", "X-TSTE-Actor": "p-a"}):
        response = rig.client.get(f"{TSTE}/datasets", headers=headers)
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "AUTHENTICATION_REQUIRED"


def test_a_good_token_acts_with_the_granted_role(rig: Rig) -> None:
    assert rig.client.get(f"{TSTE}/datasets", headers=tok(["grp-pl"])).status_code == 200


def test_a_forged_token_is_refused(rig: Rig) -> None:
    other = bearer(token(claims(groups=["grp-admin"], exp=FAR_FUTURE), secret=b"x" * 32))
    assert rig.client.get(f"{TSTE}/datasets", headers=other).status_code == 401


def test_naming_a_role_that_was_not_granted_is_refused(rig: Rig) -> None:
    response = rig.client.get(f"{TSTE}/audit", headers={**tok(["grp-pl"]), "X-TSTE-Role": "admin"})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "TSTE_ROLE_NOT_GRANTED"


def test_a_group_nobody_mapped_grants_nothing(rig: Rig) -> None:
    response = rig.client.get(f"{TSTE}/datasets", headers=tok(["grp-unknown"]))
    assert response.status_code == 403


def test_several_granted_roles_need_a_choice_and_only_among_them(rig: Rig) -> None:
    both = tok(["grp-pl", "grp-staff"])
    assert rig.client.get(f"{TSTE}/datasets", headers=both).status_code == 400
    assert (
        rig.client.get(f"{TSTE}/datasets", headers={**both, "X-TSTE-Role": "staffing"}).status_code
        == 200
    )
    assert (
        rig.client.get(f"{TSTE}/datasets", headers={**both, "X-TSTE-Role": "member"}).status_code
        == 403
    )


def test_the_audit_records_the_pseudonym_never_the_actor_header_or_the_real_id(rig: Rig) -> None:
    headers = {**tok(["grp-pl"], sub="employee-9"), "X-TSTE-Actor": "forged-actor"}
    rig.client.get(f"{TSTE}/datasets", headers=headers)
    events = rig.client.get(f"{TSTE}/audit?limit=50", headers=tok(["grp-admin"], sub="adm")).json()[
        "events"
    ]
    actors = {e["actorId"] for e in events}
    assert pseudonymize(PSEUDONYM_KEY, ISSUER, "employee-9") in actors
    assert "forged-actor" not in actors
    assert not any("employee-9" in str(e) for e in events)


def test_an_unlinked_member_cannot_reach_any_persons_data(rig: Rig) -> None:
    headers = {**tok(["grp-member"]), "X-TSTE-Actor": "p-c"}
    response = rig.client.get(f"{TSTE}/me/profile", params={"datasetId": DS}, headers=headers)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "TSTE_PERSON_NOT_LINKED"


def test_a_linked_member_reaches_only_their_own_person_whatever_actor_they_name(
    rig: Rig,
) -> None:
    rig.link("employee-1", "p-c")
    for named in ({}, {"X-TSTE-Actor": "p-a"}, {"X-TSTE-Actor": "someone-else"}):
        response = rig.client.get(
            f"{TSTE}/me/profile", params={"datasetId": DS}, headers={**tok(["grp-member"]), **named}
        )
        assert response.status_code == 200
        assert response.json()["personId"] == "p-c"


def test_two_logins_linked_to_two_people_stay_apart(rig: Rig) -> None:
    rig.link("employee-1", "p-c")
    rig.link("employee-2", "p-a")
    ids = {
        sub: rig.client.get(
            f"{TSTE}/me/profile",
            params={"datasetId": DS},
            headers=tok(["grp-member"], sub=sub),
        ).json()["personId"]
        for sub in ("employee-1", "employee-2")
    }
    assert ids == {"employee-1": "p-c", "employee-2": "p-a"}


def test_a_link_is_not_used_by_a_role_that_is_not_member(rig: Rig) -> None:
    rig.link("employee-1", "p-c")
    response = rig.client.get(
        f"{TSTE}/me/profile", params={"datasetId": DS}, headers=tok(["grp-pl"])
    )
    assert response.status_code == 403


def test_oidc_for_one_context_leaves_the_other_alone() -> None:
    rig = next(make(settings(dfi_auth=None)))
    demo = {"X-DFI-Role": "member", "X-DFI-Actor": "demo-member"}
    assert rig.client.get(f"{DFI}/requests", headers=demo).status_code == 200
    assert rig.client.get(f"{TSTE}/datasets", headers=demo).status_code == 401


def test_oidc_without_an_authenticator_refuses_everything_outside_production() -> None:
    rig = next(make(with_auth=False))
    for url, headers in (
        (f"{TSTE}/datasets", tok(["grp-pl"])),
        (f"{DFI}/requests", tok(["grp-pl"])),
    ):
        response = rig.client.get(url, headers=headers)
        assert response.status_code == 401
        assert response.json()["error"]["code"].endswith("AUTH_NOT_CONFIGURED")


# ---- DFI ----


def test_dfi_uses_the_verified_identity_and_ignores_the_claimed_one(rig: Rig) -> None:
    mine = tok(["grp-member"], sub="employee-1")
    forged = {"X-DFI-Role": "admin", "X-DFI-Actor": "demo-admin"}
    assert rig.client.get(f"{DFI}/requests", headers={**mine, **forged}).status_code == 403
    assert rig.client.get(f"{DFI}/requests", headers=forged).status_code == 401
    assert rig.client.get(f"{DFI}/requests", headers=mine).status_code == 200


def test_dfi_actor_in_the_record_is_the_pseudonym(rig: Rig) -> None:
    body = {
        "projectRef": "project-demo-a",
        "question": "検証対象を追加するか",
        "decisionType": "priority_change",
        "dueAt": "2100-01-01T00:00:00+00:00",
    }
    member = {**tok(["grp-member"], sub="employee-1"), "X-DFI-Actor": "demo-member"}
    created = rig.client.post(f"{DFI}/requests", json=body, headers=member)
    assert created.status_code == 201
    assert created.json()["request"]["requesterRef"] == pseudonymize(
        PSEUDONYM_KEY, ISSUER, "employee-1"
    )
    assert created.json()["isMine"] is True


def test_a_dfi_role_is_taken_from_the_grant_not_from_the_header(rig: Rig) -> None:
    body = {
        "projectRef": "project-demo-a",
        "question": "検証対象を追加するか",
        "decisionType": "priority_change",
        "dueAt": "2100-01-01T00:00:00+00:00",
    }
    rid = rig.client.post(
        f"{DFI}/requests", json=body, headers=tok(["grp-member"], sub="requester")
    ).json()["request"]["requestId"]
    rig.client.post(f"{DFI}/requests/{rid}/submit", headers=tok(["grp-member"], sub="requester"))
    # a member cannot review by naming the PL role; the real PL can
    sneaky = {**tok(["grp-member"], sub="other"), "X-DFI-Role": "pl"}
    refused = rig.client.post(
        f"{DFI}/requests/{rid}/record-agreement", json={"expectedRevision": 1}, headers=sneaky
    )
    assert refused.status_code == 403
    done = rig.client.post(
        f"{DFI}/requests/{rid}/record-agreement",
        json={"expectedRevision": 1},
        headers=tok(["grp-pl"], sub="the-pl"),
    )
    assert done.status_code == 200


def test_dfi_with_a_demo_header_user_and_a_token_user_do_not_mix_up(rig: Rig) -> None:
    a = tok(["grp-member"], sub="employee-a")
    b = tok(["grp-member"], sub="employee-b")
    body = {
        "projectRef": "project-demo-a",
        "question": "検証対象を追加するか",
        "decisionType": "priority_change",
        "dueAt": "2100-01-01T00:00:00+00:00",
    }
    rid = rig.client.post(f"{DFI}/requests", json=body, headers=a).json()["request"]["requestId"]
    assert rig.client.get(f"{DFI}/requests/{rid}", headers=b).status_code == 404


# ---- production ----


def test_production_with_oidc_and_no_verifier_does_not_start() -> None:
    with pytest.raises(RuntimeError):
        create_app(
            settings=settings(environment=ApiEnvironment.PRODUCTION),
            session_factory=sessionmaker(create_engine("sqlite+pysqlite:///:memory:")),
        )


def test_production_never_accepts_the_demo_identity() -> None:
    for field in ("tste_auth", "dfi_auth"):
        changes: dict[str, Any] = {field: "demo"}
        with pytest.raises(ValueError):
            ApiSettings(environment=ApiEnvironment.PRODUCTION, **changes)


def test_production_with_a_verifier_trusts_the_token_and_nothing_else() -> None:
    rig = next(make(settings(environment=ApiEnvironment.PRODUCTION)))
    assert rig.client.get(f"{TSTE}/datasets", headers={"X-TSTE-Role": "admin"}).status_code == 401
    assert rig.client.get(f"{TSTE}/datasets", headers=tok(["grp-pl"])).status_code == 200


def test_production_with_nothing_configured_still_refuses_everything() -> None:
    rig = next(make(ApiSettings(environment=ApiEnvironment.PRODUCTION, dfi=True), with_auth=False))
    assert rig.client.get(f"{TSTE}/datasets", headers=tok(["grp-pl"])).status_code == 401
    assert rig.client.get(f"{DFI}/requests", headers=tok(["grp-pl"])).status_code == 401


def test_the_test_verifier_is_not_what_production_code_ships() -> None:
    import app.auth.oidc as oidc

    assert not hasattr(oidc, "HmacTestVerifier") and HmacTestVerifier.__module__.startswith(
        "tests."
    )
