"""Defences that must hold even when the signature verifier is wrong or too permissive."""

from typing import Any

import pytest

from app.auth.identity import AuthenticationError
from app.settings import ApiEnvironment, ApiSettings
from tests.auth.idp import authenticator, b64, bearer, claims, token


class AcceptsAnything:
    """A broken verifier that says yes to everything: the claims checks must still hold."""

    def verify(self, *_: Any, **__: Any) -> bool:
        return True


def refused(headers: dict[str, str]) -> None:
    with pytest.raises(AuthenticationError):
        authenticator(verifier=AcceptsAnything()).authenticate(headers)


def test_the_permissive_verifier_really_does_accept_a_good_token() -> None:
    assert authenticator(verifier=AcceptsAnything()).authenticate(bearer(token()))


@pytest.mark.parametrize("alg", ["none", "None", "NONE", "", "HS512", "RS256", "ES256", "hs256"])
def test_an_algorithm_outside_the_allowlist_is_refused_before_the_verifier_is_asked(
    alg: str,
) -> None:
    refused(bearer(token(header={"alg": alg})))


def test_a_header_with_no_algorithm_or_a_critical_extension_is_refused() -> None:
    refused(bearer(token(header={"alg": ...})))
    refused(bearer(token(header={"crit": ["b64"]})))


@pytest.mark.parametrize("scheme", ["Basic", "Token", "Bear", "Bearer:", "bearerx"])
def test_only_the_bearer_scheme_is_accepted(scheme: str) -> None:
    refused({"Authorization": f"{scheme} {token()}"})


def test_a_token_with_the_wrong_number_of_parts_is_refused() -> None:
    good = token()
    refused(bearer(good + ".extra"))
    refused(bearer(".".join(good.split(".")[:2])))
    head, payload, _ = good.split(".")
    refused(bearer(f"{head}.{payload}."))
    refused(bearer(f"{head}..{b64(b'sig')}"))


def test_the_claims_are_still_checked_when_the_signature_is_not() -> None:
    for bad in (
        claims(iss="https://evil.example"),
        claims(aud="x"),
        claims(exp=1),
        claims(sub=""),
    ):
        refused(bearer(token(bad)))


def test_a_number_claim_that_is_a_boolean_or_text_is_refused() -> None:
    refused(bearer(token(claims(exp=True))))
    refused(bearer(token(claims(exp="9999999999"))))
    refused(bearer(token(claims(nbf=True))))


# ---- settings ----


def test_an_unknown_auth_mode_is_refused_whichever_way_it_arrives(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(ValueError):
        ApiSettings(tste_auth="saml")
    with pytest.raises(ValueError):
        ApiSettings(dfi_auth="header")
    monkeypatch.setenv("NETWORK_COMPASS_TSTE_AUTH", "saml")
    with pytest.raises(ValueError):
        ApiSettings.from_environment()


def test_the_auth_environment_variables_are_read(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NETWORK_COMPASS_ENVIRONMENT", "production")
    monkeypatch.setenv("NETWORK_COMPASS_TSTE_AUTH", "oidc")
    monkeypatch.setenv("NETWORK_COMPASS_DFI_AUTH", "OIDC")
    monkeypatch.setenv("NETWORK_COMPASS_OIDC_ISSUER", " https://idp.example ")
    monkeypatch.setenv("NETWORK_COMPASS_OIDC_AUDIENCE", "nc")
    monkeypatch.setenv("NETWORK_COMPASS_OIDC_ALGORITHMS", "RS256, ES384")
    monkeypatch.setenv("NETWORK_COMPASS_OIDC_PSEUDONYM_KEY", "k" * 40)
    monkeypatch.setenv("NETWORK_COMPASS_TSTE_ROLE_MAP", "g1=pl, g2=staffing")
    monkeypatch.setenv("NETWORK_COMPASS_DFI_ROLE_MAP", "g3=member")
    s = ApiSettings.from_environment()
    assert s.environment is ApiEnvironment.PRODUCTION
    assert (s.tste_auth, s.dfi_auth) == ("oidc", "oidc")
    assert (s.oidc_issuer, s.oidc_audience) == ("https://idp.example", "nc")
    assert s.oidc_algorithms == ("RS256", "ES384")
    assert s.tste_role_map == (("g1", "pl"), ("g2", "staffing"))
    assert s.dfi_role_map == (("g3", "member"),)


def test_the_pseudonym_key_never_appears_in_the_settings_text() -> None:
    s = ApiSettings(oidc_pseudonym_key="super-secret-key-material-0123456789")
    assert "super-secret" not in repr(s) and "super-secret" not in str(s)


@pytest.mark.parametrize("bad", ["justgroup", "=role", "group=", "a=b,c"])
def test_a_malformed_role_map_stops_the_start(monkeypatch: pytest.MonkeyPatch, bad: str) -> None:
    monkeypatch.setenv("NETWORK_COMPASS_TSTE_ROLE_MAP", bad)
    with pytest.raises(ValueError):
        ApiSettings.from_environment()


def test_nothing_is_configured_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "NETWORK_COMPASS_TSTE_AUTH",
        "NETWORK_COMPASS_DFI_AUTH",
        "NETWORK_COMPASS_TSTE_ROLE_MAP",
        "NETWORK_COMPASS_OIDC_ALGORITHMS",
    ):
        monkeypatch.delenv(name, raising=False)
    s = ApiSettings.from_environment()
    assert (s.tste_auth, s.dfi_auth, s.tste_role_map) == (None, None, ())
    assert s.oidc_algorithms == ("RS256", "ES256")
