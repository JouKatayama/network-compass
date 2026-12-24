"""The JWKS signature verifier with real RSA and EC keys (ADR-016, stage 4)."""

import hashlib
import hmac
import json
from collections.abc import Callable
from typing import Any
from urllib.error import URLError

import jwt
import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth.factory import build_authenticator
from app.auth.identity import AuthenticationError
from app.auth.jwks import HttpJwksFetcher, JwksSignatureVerifier, _NoRedirects
from app.auth.oidc import OidcAuthenticator, OidcConfig
from app.auth.pseudonym import pseudonymize
from app.infrastructure.database import Base
from app.main import create_app
from app.settings import ApiEnvironment, ApiSettings
from tests.auth.idp import ISSUER, NOW, PSEUDONYM_KEY, b64, bearer, claims

SIGNING_INPUT = b"header.payload"


class Pair:
    def __init__(self, alg: str, private: Any, kid: str) -> None:
        self.alg, self.private, self.kid = alg, private, kid

    def jwk(self, **changes: Any) -> dict[str, Any]:
        algo = jwt.get_algorithm_by_name(self.alg)
        body = json.loads(algo.to_jwk(self.private.public_key()))
        body.pop("key_ops", None)
        body["kid"] = self.kid
        body.update(changes)
        return {k: v for k, v in body.items() if v is not None}

    def private_jwk(self) -> dict[str, Any]:
        body = json.loads(jwt.get_algorithm_by_name(self.alg).to_jwk(self.private))
        body["kid"] = self.kid
        return dict(body)

    def sign(self, signing_input: bytes) -> bytes:
        return bytes(jwt.get_algorithm_by_name(self.alg).sign(signing_input, self.private))


def rsa_pair(kid: str, bits: int = 2048, alg: str = "RS256") -> Pair:
    return Pair(alg, rsa.generate_private_key(65537, bits), kid)


def ec_pair(kid: str, alg: str = "ES256", curve: type[ec.EllipticCurve] = ec.SECP256R1) -> Pair:
    return Pair(alg, ec.generate_private_key(curve()), kid)


@pytest.fixture(scope="module")
def rs_a() -> Pair:
    return rsa_pair("rsa-a")


@pytest.fixture(scope="module")
def rs_b() -> Pair:
    return rsa_pair("rsa-b")


@pytest.fixture(scope="module")
def es_a() -> Pair:
    return ec_pair("ec-a")


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class KeySet:
    """A stand-in for the provider's key set: counts fetches, can change, can fail."""

    def __init__(self, *keys: dict[str, Any]) -> None:
        self.keys: Any = list(keys)
        self.calls = 0
        self.fail = False

    def __call__(self) -> dict[str, Any]:
        self.calls += 1
        if self.fail:
            raise ValueError("provider unreachable")
        return {"keys": self.keys}


def fixed_answer(body: dict[str, Any]) -> Callable[[], dict[str, Any]]:
    return lambda: body


def verifier(
    keyset: KeySet, *algorithms: str, clock: Clock | None = None, **changes: Any
) -> JwksSignatureVerifier:
    return JwksSignatureVerifier(
        keyset, algorithms=algorithms or ("RS256", "ES256"), clock=clock or Clock(), **changes
    )


def check(
    v: JwksSignatureVerifier, pair: Pair, *, kid: Any = "same", data: bytes = SIGNING_INPUT
) -> bool:
    use = pair.kid if kid == "same" else kid
    return v.verify(data, pair.sign(SIGNING_INPUT), alg=pair.alg, kid=use)


# ---- which signatures count ----


def test_a_genuine_rsa_and_ec_signature_is_accepted(rs_a: Pair, es_a: Pair) -> None:
    v = verifier(KeySet(rs_a.jwk(), es_a.jwk()))
    assert check(v, rs_a) is True
    assert check(v, es_a) is True


def test_other_rsa_variants_and_ec_curves_work_when_allowed(rs_a: Pair) -> None:
    ps = Pair("PS256", rs_a.private, "ps")
    es384 = ec_pair("ec384", "ES384", ec.SECP384R1)
    v = verifier(KeySet(ps.jwk(), es384.jwk()), "PS256", "ES384")
    assert check(v, ps) is True
    assert check(v, es384) is True


def test_a_tampered_message_or_signature_is_refused(rs_a: Pair, es_a: Pair) -> None:
    v = verifier(KeySet(rs_a.jwk(), es_a.jwk()))
    assert check(v, rs_a, data=b"header.PAYLOAD") is False
    assert v.verify(SIGNING_INPUT, b"", alg="RS256", kid="rsa-a") is False
    assert v.verify(SIGNING_INPUT, b"\x00" * 64, alg="ES256", kid="ec-a") is False
    assert v.verify(SIGNING_INPUT, rs_a.sign(SIGNING_INPUT)[:-1], alg="RS256", kid="rsa-a") is False


def test_a_signature_by_another_key_with_the_same_kid_is_refused(rs_a: Pair, rs_b: Pair) -> None:
    forged = Pair("RS256", rs_b.private, "rsa-a")
    assert check(verifier(KeySet(rs_a.jwk())), forged) is False


def test_an_algorithm_that_was_not_allowed_is_refused(rs_a: Pair, es_a: Pair) -> None:
    v = verifier(KeySet(rs_a.jwk(), es_a.jwk()), "ES256")
    assert check(v, rs_a) is False
    assert check(v, es_a) is True


def test_symmetric_and_unknown_algorithms_can_not_even_be_configured() -> None:
    for bad in ("HS256", "none", "EdDSA", ""):
        with pytest.raises(ValueError):
            JwksSignatureVerifier(KeySet(), algorithms=(bad,))
    with pytest.raises(ValueError):
        JwksSignatureVerifier(KeySet(), algorithms=())


def test_a_token_that_uses_the_public_key_as_an_hmac_secret_is_refused(rs_a: Pair) -> None:
    public_pem = rs_a.private.public_key().public_bytes(
        Encoding.PEM, PublicFormat.SubjectPublicKeyInfo
    )
    head = b64(json.dumps({"alg": "HS256", "kid": "rsa-a"}).encode())
    body = b64(json.dumps(claims(exp=int(NOW.timestamp()) + 600)).encode())
    mac = hmac.new(public_pem, f"{head}.{body}".encode(), hashlib.sha256).digest()
    token = f"{head}.{body}.{b64(mac)}"
    config = OidcConfig(
        issuer=ISSUER,
        audience="network-compass",
        allowed_algorithms=frozenset({"RS256"}),
        pseudonym_key=PSEUDONYM_KEY,
    )
    auth = OidcAuthenticator(config, verifier(KeySet(rs_a.jwk()), "RS256"), clock=lambda: NOW)
    with pytest.raises(AuthenticationError):
        auth.authenticate(bearer(token))


# ---- which key may be used ----


def test_a_key_of_the_wrong_type_or_curve_is_never_used(es_a: Pair) -> None:
    # The token claims RS256 but the published key is EC.
    v = verifier(KeySet(es_a.jwk()))
    assert v.verify(SIGNING_INPUT, es_a.sign(SIGNING_INPUT), alg="RS256", kid="ec-a") is False
    # The token claims ES256 but the published key is on P-384.
    p384 = ec_pair("p384", "ES384", ec.SECP384R1)
    v = verifier(KeySet(p384.jwk()))
    assert v.verify(SIGNING_INPUT, p384.sign(SIGNING_INPUT), alg="ES256", kid="p384") is False
    assert check(verifier(KeySet(p384.jwk()), "ES384"), p384) is True


def test_a_key_on_another_curve_is_refused_even_when_the_signature_fits(es_a: Pair) -> None:
    # A P-384 key signing with SHA-256 and a 96-byte r||s: PyJWT would take it as "ES256".
    p384 = ec_pair("p384", "ES384", ec.SECP384R1)
    r, s = decode_dss_signature(p384.private.sign(SIGNING_INPUT, ec.ECDSA(hashes.SHA256())))
    raw = r.to_bytes(48, "big") + s.to_bytes(48, "big")
    v = verifier(KeySet(p384.jwk()))
    assert v.verify(SIGNING_INPUT, raw, alg="ES256", kid="p384") is False


def test_a_key_set_that_carries_a_private_key_is_refused(rs_a: Pair, es_a: Pair) -> None:
    # PyJWT would happily verify with a private EC key; a public key set must never hold one.
    assert check(verifier(KeySet(es_a.private_jwk())), es_a) is False
    assert check(verifier(KeySet(rs_a.private_jwk())), rs_a) is False


@pytest.mark.parametrize(
    "changes",
    [
        {"use": "enc"},
        {"alg": "RS384"},
        {"key_ops": ["encrypt"]},
        {"key_ops": "verify"},
        {"d": "c2VjcmV0"},
    ],
)
def test_a_key_that_is_not_for_signature_checks_is_refused(
    rs_a: Pair, changes: dict[str, Any]
) -> None:
    assert check(verifier(KeySet(rs_a.jwk(**changes))), rs_a) is False


def test_a_key_that_says_it_is_for_signatures_is_accepted(rs_a: Pair) -> None:
    v = verifier(KeySet(rs_a.jwk(use="sig", alg="RS256", key_ops=["verify"])))
    assert check(v, rs_a) is True


def test_a_small_rsa_key_is_refused() -> None:
    small = rsa_pair("small", bits=1024)
    assert check(verifier(KeySet(small.jwk())), small) is False


def test_the_key_id_decides_and_a_missing_one_must_be_unambiguous(rs_a: Pair, rs_b: Pair) -> None:
    both = verifier(KeySet(rs_a.jwk(), rs_b.jwk()))
    assert check(both, rs_a) is True
    assert check(both, rs_b) is True
    assert check(both, rs_a, kid="nobody") is False
    assert check(both, rs_a, kid=None) is False  # two candidates, no kid: refuse to guess
    only = verifier(KeySet(rs_a.jwk()))
    assert check(only, rs_a, kid=None) is True  # one candidate: nothing to guess


def test_a_duplicated_key_id_is_ambiguous_and_refused(rs_a: Pair, rs_b: Pair) -> None:
    twin = rs_b.jwk(kid="rsa-a")
    assert check(verifier(KeySet(rs_a.jwk(), twin)), rs_a) is False


def test_garbage_in_the_key_set_never_raises(rs_a: Pair) -> None:
    junk: list[Any] = ["x", 5, None, {"kty": "RSA"}, {"kty": "RSA", "n": "!", "e": "!"}, rs_a.jwk()]
    assert check(verifier(KeySet(*junk)), rs_a) is True
    too_many = {
        "keys": [rs_a.jwk(), *[{}] * 100]
    }  # a usable key is in there, but the set is absurd
    bodies: list[dict[str, Any]] = [{"keys": "no"}, {"nope": []}, too_many]
    for body in bodies:
        v = JwksSignatureVerifier(fixed_answer(body), algorithms=("RS256",))
        assert check(v, rs_a) is False


# ---- the key set over time ----


def test_known_keys_are_cached_and_refreshed_when_stale(rs_a: Pair) -> None:
    clock, keyset = Clock(), KeySet(rs_a.jwk())
    v = verifier(keyset, clock=clock, cache_seconds=100, min_refresh_seconds=10)
    assert check(v, rs_a) is True
    assert check(v, rs_a) is True
    assert keyset.calls == 1
    clock.now += 50  # past the hold-back window, inside the cache time
    assert check(v, rs_a) is True
    assert keyset.calls == 1
    clock.now += 51
    assert check(v, rs_a) is True
    assert keyset.calls == 2


def test_a_rotated_key_is_picked_up_once_and_unknown_ids_do_not_hammer_the_provider(
    rs_a: Pair, rs_b: Pair
) -> None:
    clock, keyset = Clock(), KeySet(rs_a.jwk())
    v = verifier(keyset, clock=clock, cache_seconds=10_000, min_refresh_seconds=60)
    assert check(v, rs_a) is True
    keyset.keys = [rs_a.jwk(), rs_b.jwk()]
    clock.now += 61
    assert check(v, rs_b) is True  # unknown id -> one refresh -> found
    assert keyset.calls == 2
    for _ in range(5):
        assert check(v, rs_a, kid="never-published") is False
    assert keyset.calls == 2  # the key set was just refreshed: strangers do not trigger more
    clock.now += 61
    assert check(v, rs_a, kid="never-published") is False
    assert keyset.calls == 3  # once the hold-back window has passed, one more look
    for _ in range(5):
        assert check(v, rs_a, kid="never-published") is False
    assert keyset.calls == 3


def test_a_provider_outage_keeps_the_keys_already_trusted_and_adds_none(
    rs_a: Pair, rs_b: Pair
) -> None:
    clock, keyset = Clock(), KeySet(rs_a.jwk())
    v = verifier(keyset, clock=clock, cache_seconds=100, min_refresh_seconds=10)
    assert check(v, rs_a) is True
    keyset.fail = True
    keyset.keys = [rs_a.jwk(), rs_b.jwk()]
    clock.now += 500
    assert check(v, rs_a) is True  # stale but already trusted
    assert check(v, rs_b) is False  # never seen, can not be fetched


def test_a_provider_that_is_down_at_the_start_refuses_and_recovers(rs_a: Pair) -> None:
    clock, keyset = Clock(), KeySet(rs_a.jwk())
    keyset.fail = True
    v = verifier(keyset, clock=clock, min_refresh_seconds=10)
    assert check(v, rs_a) is False
    keyset.fail = False
    assert check(v, rs_a) is False  # inside the hold-back window: no new attempt yet
    clock.now += 11
    assert check(v, rs_a) is True


# ---- fetching the key set ----


class Response:
    def __init__(self, body: bytes, status: int = 200) -> None:
        self.status, self._body = status, body

    def read(self, limit: int) -> bytes:
        return self._body[:limit]

    def __enter__(self) -> "Response":
        return self

    def __exit__(self, *exc: object) -> None:
        return None


class Opener:
    def __init__(self, result: Response | Exception) -> None:
        self.result = result
        self.seen: list[tuple[str, str | None, float]] = []

    def open(self, request: Any, timeout: float) -> Response:
        self.seen.append((request.full_url, request.get_header("Accept"), timeout))
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


URL = "https://idp.example.test/keys"


def fetcher(result: Response | Exception, **changes: Any) -> tuple[HttpJwksFetcher, Opener]:
    opener = Opener(result)
    return HttpJwksFetcher(URL, opener=opener, **changes), opener  # type: ignore[arg-type]


def test_only_a_plain_https_url_is_accepted() -> None:
    for bad in (
        "http://idp.example.test/keys",
        "ftp://idp.example.test/keys",
        "https://user:pw@idp.example.test/keys",
        "https:///keys",
        "file:///etc/passwd",
        "",
    ):
        with pytest.raises(ValueError):
            HttpJwksFetcher(bad)


def test_the_fetcher_reads_one_fixed_url_with_a_timeout() -> None:
    f, opener = fetcher(Response(b'{"keys": []}'), timeout_seconds=3)
    assert f() == {"keys": []}
    assert opener.seen == [(URL, "application/json", 3)]


@pytest.mark.parametrize(
    "result",
    [
        Response(b'{"keys": []}', status=302),
        Response(b"[]"),
        Response(b"not json"),
        Response(b'{"keys": [' + b"1," * 200 + b"1]}"),
        URLError("unreachable"),
    ],
)
def test_a_bad_answer_from_the_provider_is_an_error_not_a_key_set(result: Any) -> None:
    f, _ = fetcher(result, max_bytes=100)
    with pytest.raises(ValueError):
        f()


def test_a_key_set_over_the_size_cap_is_refused_even_if_the_start_is_valid_json() -> None:
    f, _ = fetcher(Response(b'{"keys": []}' + b" " * 200), max_bytes=100)
    with pytest.raises(ValueError):
        f()


def test_redirects_are_never_followed() -> None:
    assert _NoRedirects().redirect_request() is None


# ---- wiring ----


def settings(**changes: Any) -> ApiSettings:
    base: dict[str, Any] = {
        "environment": ApiEnvironment.PRODUCTION,
        "tste_auth": "oidc",
        "oidc_issuer": ISSUER,
        "oidc_audience": "network-compass",
        "oidc_jwks_url": URL,
        "oidc_algorithms": ("RS256", "ES256"),
        "oidc_pseudonym_key": "k" * 40,
        "tste_role_map": (("grp-pl", "pl"),),
    }
    return ApiSettings(**{**base, **changes})


def test_an_http_key_set_url_is_refused_at_configuration() -> None:
    with pytest.raises(ValueError):
        ApiSettings(oidc_jwks_url="http://idp.example.test/keys")


def test_the_key_set_url_is_read_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NETWORK_COMPASS_OIDC_JWKS_URL", f" {URL} ")
    assert ApiSettings.from_environment().oidc_jwks_url == URL
    monkeypatch.delenv("NETWORK_COMPASS_OIDC_JWKS_URL")
    assert ApiSettings.from_environment().oidc_jwks_url == ""


def test_the_groups_claim_defaults_to_groups_and_can_be_renamed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("NETWORK_COMPASS_OIDC_GROUPS_CLAIM", raising=False)
    assert ApiSettings.from_environment().oidc_groups_claim == "groups"
    monkeypatch.setenv("NETWORK_COMPASS_OIDC_GROUPS_CLAIM", " roles ")
    assert ApiSettings.from_environment().oidc_groups_claim == "roles"
    monkeypatch.setenv("NETWORK_COMPASS_OIDC_GROUPS_CLAIM", "   ")
    assert ApiSettings.from_environment().oidc_groups_claim == "groups"
    for bad in ("", "x" * 65):
        with pytest.raises(ValueError):
            ApiSettings(oidc_groups_claim=bad)


def test_the_configured_groups_claim_is_the_one_that_grants_roles(
    rs_a: Pair, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Only the network fetch is replaced; the authenticator is the one the factory builds.
    monkeypatch.setattr("app.auth.factory.HttpJwksFetcher", lambda url: KeySet(rs_a.jwk()))
    far = 4_102_444_800
    payload = {**claims(exp=far, iat=0), "roles": ["grp-pl"], "groups": ["grp-admin"]}
    head = b64(json.dumps({"alg": "RS256", "kid": "rsa-a"}).encode())
    body = b64(json.dumps(payload).encode())
    token = f"{head}.{body}.{b64(rs_a.sign(f'{head}.{body}'.encode()))}"
    for claim, expected in (("roles", {"grp-pl"}), ("groups", {"grp-admin"})):
        auth = build_authenticator(settings(oidc_groups_claim=claim))
        assert auth is not None
        assert auth.authenticate(bearer(token)).groups == frozenset(expected)


def test_nothing_is_built_unless_oidc_is_asked_for_and_a_key_set_is_named() -> None:
    assert build_authenticator(settings(oidc_jwks_url="")) is None
    assert build_authenticator(settings(tste_auth=None, dfi_auth=None)) is None
    assert build_authenticator(settings(tste_auth="demo", environment=ApiEnvironment.TEST)) is None
    assert isinstance(build_authenticator(settings()), OidcAuthenticator)
    assert isinstance(
        build_authenticator(settings(tste_auth=None, dfi_auth="oidc")), OidcAuthenticator
    )


def test_a_context_that_alone_asks_for_oidc_gets_an_authenticator() -> None:
    # Journal and Growth were missing here: set alone to oidc, they had no authenticator.
    contexts = ("tste_auth", "dfi_auth", "tci_auth", "journal_auth", "growth_auth")
    for only in contexts:
        quiet: dict[str, Any] = dict.fromkeys(contexts)
        assert isinstance(
            build_authenticator(settings(**{**quiet, only: "oidc"})), OidcAuthenticator
        ), only


def test_production_starts_with_only_tci_asking_for_oidc_and_refuses_without_a_key_set() -> None:
    quiet = {"tste_auth": None, "dfi_auth": None, "tci_auth": "oidc"}
    sessions = memory_sessions()
    create_app(settings=settings(**quiet), session_factory=sessions)
    with pytest.raises(RuntimeError):
        create_app(settings=settings(**quiet, oidc_jwks_url=""), session_factory=sessions)


def test_a_half_finished_setup_that_names_a_key_set_fails_at_start() -> None:
    for changes in (
        {"oidc_pseudonym_key": "short"},
        {"oidc_pseudonym_key": ""},
        {"oidc_issuer": ""},
        {"oidc_audience": ""},
        {"oidc_algorithms": ("HS256",)},
        {"oidc_algorithms": ()},
    ):
        with pytest.raises(ValueError):
            build_authenticator(settings(**changes))


def memory_sessions() -> sessionmaker:  # type: ignore[type-arg]
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(engine, expire_on_commit=False)


def test_production_starts_with_a_key_set_and_asks_the_network_only_when_needed() -> None:
    app = create_app(settings=settings(), session_factory=memory_sessions())
    assert isinstance(app.state.authenticator, OidcAuthenticator)  # no fetch happened yet


def test_an_injected_authenticator_wins_over_the_settings(rs_a: Pair) -> None:
    sentinel = OidcAuthenticator(
        OidcConfig(
            issuer=ISSUER,
            audience="x",
            allowed_algorithms=frozenset({"RS256"}),
            pseudonym_key=PSEUDONYM_KEY,
        ),
        verifier(KeySet(rs_a.jwk())),
    )
    app = create_app(settings=settings(), session_factory=memory_sessions(), authenticator=sentinel)
    assert app.state.authenticator is sentinel


def real_token(pair: Pair, **claim_changes: Any) -> str:
    far = 4_102_444_800
    head = b64(json.dumps({"alg": pair.alg, "kid": pair.kid, "typ": "JWT"}).encode())
    body = b64(json.dumps(claims(groups=["grp-pl"], exp=far, iat=0, **claim_changes)).encode())
    return f"{head}.{body}.{b64(pair.sign(f'{head}.{body}'.encode()))}"


def test_a_real_signed_token_reaches_the_api_and_a_forged_one_does_not(
    rs_a: Pair, rs_b: Pair
) -> None:
    keyset = KeySet(rs_a.jwk())
    config = OidcConfig(
        issuer=ISSUER,
        audience="network-compass",
        allowed_algorithms=frozenset({"RS256"}),
        pseudonym_key=PSEUDONYM_KEY,
    )
    app = create_app(
        settings=settings(),
        session_factory=memory_sessions(),
        authenticator=OidcAuthenticator(config, verifier(keyset, "RS256")),
    )
    with TestClient(app) as client:
        url = "/api/v1/tste/datasets"
        assert client.get(url, headers=bearer(real_token(rs_a))).status_code == 200
        forged = Pair("RS256", rs_b.private, "rsa-a")  # right kid, wrong key
        assert client.get(url, headers=bearer(real_token(forged))).status_code == 401
        assert client.get(url, headers={"X-TSTE-Role": "admin"}).status_code == 401


def test_the_pseudonym_the_gate_sees_is_the_keyed_one(rs_a: Pair) -> None:
    config = OidcConfig(
        issuer=ISSUER,
        audience="network-compass",
        allowed_algorithms=frozenset({"RS256"}),
        pseudonym_key=PSEUDONYM_KEY,
    )
    auth = OidcAuthenticator(config, verifier(KeySet(rs_a.jwk()), "RS256"))
    identity = auth.authenticate(bearer(real_token(rs_a, sub="employee-7")))
    assert identity.subject == pseudonymize(PSEUDONYM_KEY, ISSUER, "employee-7")
