"""OIDC access-token checks (ADR-016, option A). Signature checking is injected, never hand-rolled.

This module decides what a verified token must say: who issued it, who it is for, that it is
current, which algorithm it claims, and what groups it grants. Whether the signature is genuine is
the job of a SignatureVerifier. None ships here yet: a real one (JWKS, RS256/ES256) needs a vetted
crypto library, which is a dependency decision for stage 4. Without a verifier, nothing is
accepted.
"""

import base64
import binascii
import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol

from app.auth.identity import AuthenticationError, Identity
from app.auth.pseudonym import pseudonymize

MAX_TOKEN_CHARS = 8192
MAX_GROUPS = 100
MAX_GROUP_CHARS = 128
MAX_SUBJECT_CHARS = 256
FORBIDDEN_ALGORITHMS = frozenset({"none", "None", "NONE", ""})


class SignatureVerifier(Protocol):
    def verify(self, signing_input: bytes, signature: bytes, *, alg: str, kid: str | None) -> bool:
        """True only if the signature is genuine for this key. Must never raise on bad input."""


@dataclass(frozen=True, slots=True)
class OidcConfig:
    issuer: str
    audience: str
    allowed_algorithms: frozenset[str]
    pseudonym_key: bytes = b""
    groups_claim: str = "groups"
    leeway_seconds: int = 30

    def __post_init__(self) -> None:
        if not self.issuer or not self.audience:
            raise ValueError("an issuer and an audience are required")
        if not self.allowed_algorithms or self.allowed_algorithms & FORBIDDEN_ALGORITHMS:
            raise ValueError("allowed algorithms must be non-empty and never 'none'")
        if not 0 <= self.leeway_seconds <= 60:
            raise ValueError("leeway must be between 0 and 60 seconds")


def _decode_segment(segment: str) -> bytes:
    try:
        return base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4))
    except (binascii.Error, ValueError) as error:
        raise AuthenticationError from error


def _json_object(raw: bytes) -> dict[str, Any]:
    try:
        value = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise AuthenticationError from error
    if not isinstance(value, dict):
        raise AuthenticationError
    return value


def _bearer(headers: Mapping[str, str]) -> str:
    value = headers.get("authorization") or headers.get("Authorization") or ""
    scheme, _, token = value.partition(" ")
    if scheme.lower() != "bearer" or not token or token != token.strip():
        raise AuthenticationError
    if len(token) > MAX_TOKEN_CHARS:
        raise AuthenticationError
    return token


def _number(claims: dict[str, Any], name: str, *, required: bool) -> float | None:
    if name not in claims:
        if required:
            raise AuthenticationError
        return None
    value = claims[name]
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise AuthenticationError
    return float(value)


class OidcAuthenticator:
    def __init__(
        self,
        config: OidcConfig,
        verifier: SignatureVerifier,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._config = config
        self._verifier = verifier
        self._clock = clock

    def authenticate(self, headers: Mapping[str, str]) -> Identity:
        token = _bearer({k.lower(): v for k, v in headers.items()})
        parts = token.split(".")
        if len(parts) != 3 or not all(parts):
            raise AuthenticationError
        header = _json_object(_decode_segment(parts[0]))
        alg = header.get("alg")
        kid = header.get("kid")
        if (
            not isinstance(alg, str)
            or alg in FORBIDDEN_ALGORITHMS
            or alg not in self._config.allowed_algorithms
            or "crit" in header
            or (kid is not None and not isinstance(kid, str))
        ):
            raise AuthenticationError
        signature = _decode_segment(parts[2])
        signing_input = f"{parts[0]}.{parts[1]}".encode("ascii", errors="strict")
        try:
            genuine = self._verifier.verify(signing_input, signature, alg=alg, kid=kid)
        except Exception as error:  # a verifier that raises is a verifier that refuses
            raise AuthenticationError from error
        if genuine is not True:
            raise AuthenticationError
        return self._identity(_json_object(_decode_segment(parts[1])))

    def _identity(self, claims: dict[str, Any]) -> Identity:
        config = self._config
        if claims.get("iss") != config.issuer:
            raise AuthenticationError
        audience = claims.get("aud")
        audiences = [audience] if isinstance(audience, str) else audience
        if not isinstance(audiences, list) or config.audience not in audiences:
            raise AuthenticationError
        now = self._clock().timestamp()
        expires = _number(claims, "exp", required=True)
        if expires is None:
            raise AuthenticationError
        not_before = _number(claims, "nbf", required=False)
        issued = _number(claims, "iat", required=False)
        if now >= expires + config.leeway_seconds:
            raise AuthenticationError
        if not_before is not None and now + config.leeway_seconds < not_before:
            raise AuthenticationError
        if issued is not None and issued > now + config.leeway_seconds:
            raise AuthenticationError
        subject = claims.get("sub")
        if not isinstance(subject, str) or not subject or len(subject) > MAX_SUBJECT_CHARS:
            raise AuthenticationError
        raw_groups = claims.get(config.groups_claim, [])
        if (
            not isinstance(raw_groups, list)
            or len(raw_groups) > MAX_GROUPS
            or not all(isinstance(g, str) and 0 < len(g) <= MAX_GROUP_CHARS for g in raw_groups)
        ):
            raise AuthenticationError
        try:
            actor = pseudonymize(config.pseudonym_key, config.issuer, subject)
        except ValueError as error:
            raise AuthenticationError from error
        return Identity(subject=actor, groups=frozenset(raw_groups))
