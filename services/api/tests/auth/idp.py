"""A fake identity provider for tests: HS256 with a shared secret. Never shipped, never real."""

import base64
import hashlib
import hmac
import json
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from app.auth.oidc import OidcAuthenticator, OidcConfig

ISSUER = "https://idp.example.test"
AUDIENCE = "network-compass"
SECRET = b"test-signing-secret-not-for-real-use"
PSEUDONYM_KEY = b"k" * 40
NOW = datetime(2026, 11, 18, 12, 0, tzinfo=UTC)


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def sign(secret: bytes, signing_input: bytes) -> bytes:
    return hmac.new(secret, signing_input, hashlib.sha256).digest()


class HmacTestVerifier:
    def __init__(self, secret: bytes = SECRET) -> None:
        self._secret = secret

    def verify(self, signing_input: bytes, signature: bytes, *, alg: str, kid: str | None) -> bool:
        return alg == "HS256" and hmac.compare_digest(sign(self._secret, signing_input), signature)


def claims(**changes: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": "real-employee-id-12345",
        "exp": int(NOW.timestamp()) + 600,
        "iat": int(NOW.timestamp()) - 5,
        "groups": ["grp-pl"],
    }
    base.update(changes)
    return {k: v for k, v in base.items() if v is not Ellipsis}


def token(
    payload: Mapping[str, Any] | None = None,
    *,
    header: Mapping[str, Any] | None = None,
    secret: bytes = SECRET,
    signature: bytes | None = None,
) -> str:
    head = {"alg": "HS256", "typ": "JWT", **(header or {})}
    head = {k: v for k, v in head.items() if v is not Ellipsis}
    h = b64(json.dumps(head).encode())
    p = b64(json.dumps(payload if payload is not None else claims()).encode())
    sig = signature if signature is not None else sign(secret, f"{h}.{p}".encode())
    return f"{h}.{p}.{b64(sig)}"


def bearer(tok: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}"}


def config(**changes: Any) -> OidcConfig:
    base: dict[str, Any] = {
        "issuer": ISSUER,
        "audience": AUDIENCE,
        "allowed_algorithms": frozenset({"HS256"}),
        "pseudonym_key": PSEUDONYM_KEY,
    }
    return OidcConfig(**{**base, **changes})


def authenticator(
    *, verifier: Any = None, now: datetime = NOW, **changes: Any
) -> OidcAuthenticator:
    return OidcAuthenticator(config(**changes), verifier or HmacTestVerifier(), clock=lambda: now)
