"""What a token must say before anyone is believed (ADR-016 acceptance)."""

from datetime import timedelta
from typing import Any

import pytest

from app.auth.identity import (
    AuthenticationError,
    RoleChoiceRequiredError,
    RoleNotGrantedError,
    choose_role,
)
from app.auth.oidc import MAX_TOKEN_CHARS
from app.auth.pseudonym import pseudonymize
from tests.auth.idp import (
    ISSUER,
    NOW,
    PSEUDONYM_KEY,
    SECRET,
    HmacTestVerifier,
    authenticator,
    b64,
    bearer,
    claims,
    config,
    token,
)


def refused(headers: dict[str, str], **auth: Any) -> None:
    with pytest.raises(AuthenticationError):
        authenticator(**auth).authenticate(headers)


# ---- a good token ----


def test_a_good_token_gives_a_pseudonym_and_the_granted_groups() -> None:
    identity = authenticator().authenticate(bearer(token()))
    assert identity.groups == frozenset({"grp-pl"})
    assert identity.subject == pseudonymize(PSEUDONYM_KEY, ISSUER, "real-employee-id-12345")
    assert "real-employee-id" not in identity.subject


def test_the_header_name_and_scheme_case_do_not_matter() -> None:
    tok = token()
    assert authenticator().authenticate({"authorization": f"bearer {tok}"})
    assert authenticator().authenticate({"AUTHORIZATION": f"BEARER {tok}"})


def test_the_audience_may_be_a_list_that_contains_ours() -> None:
    tok = token(claims(aud=["other", "network-compass"]))
    assert authenticator().authenticate(bearer(tok))


def test_a_token_without_groups_is_valid_but_grants_nothing() -> None:
    assert authenticator().authenticate(bearer(token(claims(groups=...)))).groups == frozenset()


# ---- who it is for, who issued it, how long it lives ----


@pytest.mark.parametrize(
    "bad",
    [
        claims(iss="https://evil.example"),
        claims(iss=...),
        claims(aud="someone-else"),
        claims(aud=["a", "b"]),
        claims(aud=...),
        claims(aud=7),
        claims(exp=int(NOW.timestamp()) - 3600),
        claims(exp=...),
        claims(exp="9999999999"),
        claims(exp=True),
        claims(nbf=int(NOW.timestamp()) + 3600),
        claims(iat=int(NOW.timestamp()) + 3600),
        claims(sub=...),
        claims(sub=""),
        claims(sub=7),
        claims(sub="x" * 257),
    ],
)
def test_a_token_that_says_the_wrong_thing_is_refused(bad: dict[str, Any]) -> None:
    refused(bearer(token(bad)))


def test_a_little_clock_skew_is_tolerated_and_a_lot_is_not() -> None:
    just_expired = token(claims(exp=int(NOW.timestamp()) - 10))
    assert authenticator().authenticate(bearer(just_expired))
    refused(bearer(token(claims(exp=int(NOW.timestamp()) - 31))))
    refused(bearer(just_expired), now=NOW + timedelta(seconds=60))


def test_the_moment_of_expiry_plus_leeway_is_refused() -> None:
    expiry = int(NOW.timestamp()) - 30
    refused(bearer(token(claims(exp=expiry))))


def test_leeway_is_capped_and_zero_is_allowed() -> None:
    with pytest.raises(ValueError):
        config(leeway_seconds=61)
    refused(bearer(token(claims(exp=int(NOW.timestamp()) - 1))), leeway_seconds=0)


# ---- the signature and the algorithm ----


def test_a_token_signed_with_another_key_is_refused() -> None:
    refused(bearer(token(secret=b"someone-elses-secret-0123456789ab")))


def test_a_token_changed_after_signing_is_refused() -> None:
    good = token().split(".")
    forged_payload = b64(
        b'{"iss":"%s","aud":"network-compass","sub":"x","exp":9999999999,"groups":["grp-admin"]}'
        % ISSUER.encode()
    )
    refused(bearer(f"{good[0]}.{forged_payload}.{good[2]}"))


@pytest.mark.parametrize("alg", ["none", "None", "NONE", "", "HS512", "RS256", "hs256"])
def test_an_algorithm_that_is_not_allowed_is_refused(alg: str) -> None:
    refused(bearer(token(header={"alg": alg})))


def test_an_unsigned_token_is_refused_even_when_it_claims_none() -> None:
    unsigned = f"{b64(b'{"alg":"none"}')}.{b64(b'{}')}."
    refused(bearer(unsigned))
    refused(bearer(token(signature=b"\x00")))


def test_a_missing_or_non_string_algorithm_or_unknown_critical_header_is_refused() -> None:
    refused(bearer(token(header={"alg": ...})))
    refused(bearer(token(header={"alg": 5})))
    refused(bearer(token(header={"crit": ["exp"]})))
    refused(bearer(token(header={"kid": 7})))


def test_the_configuration_can_never_allow_none() -> None:
    for algs in (frozenset(), frozenset({"none"}), frozenset({"HS256", "none"})):
        with pytest.raises(ValueError):
            config(allowed_algorithms=algs)
    with pytest.raises(ValueError):
        config(issuer="")
    with pytest.raises(ValueError):
        config(audience="")


class Raising:
    def verify(self, *_: Any, **__: Any) -> bool:
        raise RuntimeError("boom")


class Truthy:
    def verify(self, *_: Any, **__: Any) -> bool:
        return 1  # type: ignore[return-value]


def test_a_verifier_that_raises_or_returns_something_vague_refuses() -> None:
    refused(bearer(token()), verifier=Raising())
    refused(bearer(token()), verifier=Truthy())


def test_a_verifier_for_the_other_secret_refuses() -> None:
    refused(bearer(token()), verifier=HmacTestVerifier(b"another-secret-another-secret-abcd"))
    assert authenticator(verifier=HmacTestVerifier(SECRET)).authenticate(bearer(token()))


# ---- the shape of the request ----


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": ""},
        {"Authorization": "Bearer"},
        {"Authorization": "Bearer "},
        {"Authorization": "Basic dXNlcjpwYXNz"},
        {"Authorization": "Bearer  two-spaces"},
        {"Authorization": "Bearer a.b"},
        {"Authorization": "Bearer a..c"},
        {"Authorization": "Bearer !!!.!!!.!!!"},
        {"X-TSTE-Role": "admin", "X-TSTE-Actor": "p-a"},
    ],
)
def test_a_request_without_a_proper_bearer_token_is_refused(headers: dict[str, str]) -> None:
    refused(headers)


def test_parts_that_are_not_json_objects_are_refused() -> None:
    for payload in (b"not json", b"[1,2]", b'"text"', b"\xff\xfe"):
        refused(bearer(f"{b64(b'{"alg":"HS256"}')}.{b64(payload)}.{b64(b'sig')}"))


def test_an_oversized_token_is_refused() -> None:
    refused(bearer(token(claims(groups=["g"] * 5) | {"pad": "x" * MAX_TOKEN_CHARS})))


@pytest.mark.parametrize(
    "groups",
    ["grp-pl", {"a": 1}, [1, 2], ["ok", None], [""], ["g" * 129], ["g"] * 101],
)
def test_groups_that_are_not_a_sane_list_of_names_are_refused(groups: Any) -> None:
    refused(bearer(token(claims(groups=groups))))


def test_the_groups_claim_name_is_configurable() -> None:
    tok = token(claims(groups=..., roles=["r1"]))
    assert authenticator(groups_claim="roles").authenticate(bearer(tok)).groups == {"r1"}


# ---- the pseudonym ----


def test_a_pseudonym_is_stable_and_depends_on_issuer_subject_and_key() -> None:
    a = pseudonymize(PSEUDONYM_KEY, "iss", "sub")
    assert a == pseudonymize(PSEUDONYM_KEY, "iss", "sub")
    assert a != pseudonymize(PSEUDONYM_KEY, "iss", "sub2")
    assert a != pseudonymize(PSEUDONYM_KEY, "iss2", "sub")
    assert a != pseudonymize(b"z" * 40, "iss", "sub")
    assert a.startswith("u-") and len(a) == 34


def test_a_short_key_or_an_empty_part_is_refused() -> None:
    with pytest.raises(ValueError):
        pseudonymize(b"short", "iss", "sub")
    with pytest.raises(ValueError):
        pseudonymize(PSEUDONYM_KEY, "", "sub")
    with pytest.raises(ValueError):
        pseudonymize(PSEUDONYM_KEY, "iss", "")


def test_a_missing_pseudonym_key_makes_every_token_unusable() -> None:
    refused(bearer(token()), pseudonym_key=b"")


def test_the_pseudonym_fits_the_actor_id_format_both_contexts_use() -> None:
    from app.dfi.domain.governance import Actor as DfiActor
    from app.tste.domain.governance import Actor as TsteActor

    subject = authenticator().authenticate(bearer(token())).subject
    DfiActor(role="member", actor_id=subject)  # type: ignore[arg-type]
    TsteActor(role="member", actor_id=subject)  # type: ignore[arg-type]


# ---- roles ----

MAPPING = {"grp-pl": "pl", "grp-staff": "staffing", "grp-hr": "tno_hr"}


def test_a_single_granted_role_is_used_without_being_named() -> None:
    assert choose_role(frozenset({"grp-pl"}), MAPPING, None) == "pl"


def test_several_granted_roles_need_a_choice_among_them() -> None:
    groups = frozenset({"grp-pl", "grp-staff"})
    with pytest.raises(RoleChoiceRequiredError):
        choose_role(groups, MAPPING, None)
    assert choose_role(groups, MAPPING, "staffing") == "staffing"


def test_a_role_that_was_not_granted_cannot_be_named() -> None:
    for requested in ("admin", "tno_hr", "member"):
        with pytest.raises(RoleNotGrantedError):
            choose_role(frozenset({"grp-pl"}), MAPPING, requested)


def test_unmapped_or_no_groups_grant_nothing() -> None:
    for groups in (frozenset(), frozenset({"grp-unknown"})):
        with pytest.raises(RoleNotGrantedError):
            choose_role(groups, MAPPING, None)
        with pytest.raises(RoleNotGrantedError):
            choose_role(groups, MAPPING, "pl")


def test_two_groups_for_the_same_role_are_one_role() -> None:
    assert choose_role(frozenset({"a", "b"}), {"a": "pl", "b": "pl"}, None) == "pl"
