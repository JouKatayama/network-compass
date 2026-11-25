"""A SignatureVerifier for a real identity provider: its published keys (JWKS), asymmetric only.

The cryptography is PyJWT's (with `cryptography` underneath). This module only decides which key may
check a token and refuses anything doubtful; it never hand-rolls a signature check. Fail closed:
every doubt, error or surprise is "not genuine".
"""

import json
import logging
import threading
import time
from collections.abc import Callable, Iterable, Mapping
from typing import Any
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, OpenerDirector, Request, build_opener

import jwt
from jwt import PyJWK

LOGGER = logging.getLogger(__name__)

# alg -> (key type, curve). HS* is deliberately absent: with a public key as the "secret" it is the
# classic algorithm-confusion attack.
SUPPORTED_ALGORITHMS: dict[str, tuple[str, str | None]] = {
    "RS256": ("RSA", None),
    "RS384": ("RSA", None),
    "RS512": ("RSA", None),
    "PS256": ("RSA", None),
    "PS384": ("RSA", None),
    "PS512": ("RSA", None),
    "ES256": ("EC", "P-256"),
    "ES384": ("EC", "P-384"),
    "ES512": ("EC", "P-521"),
}
MIN_RSA_BITS = 2048
MAX_JWKS_BYTES = 64 * 1024
MAX_KEYS = 50


class _NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> Request | None:
        return None


class HttpJwksFetcher:
    """Reads the key set from one fixed https URL. No redirects, a timeout and a size cap."""

    def __init__(
        self,
        url: str,
        *,
        timeout_seconds: float = 5.0,
        max_bytes: int = MAX_JWKS_BYTES,
        opener: OpenerDirector | None = None,
    ) -> None:
        parts = urlsplit(url)
        if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
            raise ValueError("the JWKS URL must be https and carry no credentials")
        self._url = url
        self._timeout = timeout_seconds
        self._max_bytes = max_bytes
        self._opener = opener or build_opener(_NoRedirects)

    def __call__(self) -> Mapping[str, Any]:
        request = Request(self._url, headers={"Accept": "application/json"})
        try:
            with self._opener.open(request, timeout=self._timeout) as response:
                if response.status != 200:
                    raise ValueError(f"the key set answered {response.status}")
                body = response.read(self._max_bytes + 1)
        except URLError as error:
            raise ValueError("the key set could not be fetched") from error
        if len(body) > self._max_bytes:
            raise ValueError("the key set is too large")
        parsed = json.loads(body)
        if not isinstance(parsed, dict):
            raise ValueError("the key set is not a JSON object")
        return parsed


class JwksSignatureVerifier:
    def __init__(
        self,
        fetch: Callable[[], Mapping[str, Any]],
        *,
        algorithms: Iterable[str],
        cache_seconds: float = 3600.0,
        min_refresh_seconds: float = 60.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        allowed = frozenset(algorithms)
        if not allowed or not allowed <= SUPPORTED_ALGORITHMS.keys():
            raise ValueError(
                "algorithms must be a non-empty subset of: "
                + ", ".join(sorted(SUPPORTED_ALGORITHMS))
            )
        self._fetch = fetch
        self._algorithms = allowed
        self._cache_seconds = cache_seconds
        self._min_refresh = min_refresh_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._keys: list[Any] = []
        self._fetched_at: float | None = None
        self._last_attempt: float | None = None

    def verify(self, signing_input: bytes, signature: bytes, *, alg: str, kid: str | None) -> bool:
        try:
            if alg not in self._algorithms:
                return False
            key = self._key_for(alg, kid)
            if key is None:
                return False
            return bool(jwt.get_algorithm_by_name(alg).verify(signing_input, key, signature))
        except Exception:  # a verifier that cannot decide refuses
            LOGGER.warning("signature check refused after an error", exc_info=True)
            return False

    def _key_for(self, alg: str, kid: str | None) -> Any | None:
        with self._lock:
            now = self._clock()
            if self._fetched_at is None or now - self._fetched_at >= self._cache_seconds:
                self._refresh(now)
            found = self._pick(alg, kid)
            if found is None and self._refresh_allowed(now):
                # An unknown key id usually means the provider rotated its keys.
                self._refresh(now)
                found = self._pick(alg, kid)
            return found

    def _refresh_allowed(self, now: float) -> bool:
        return self._last_attempt is None or now - self._last_attempt >= self._min_refresh

    def _refresh(self, now: float) -> None:
        if not self._refresh_allowed(now):
            return
        self._last_attempt = now
        try:
            keys = self._fetch().get("keys")
            if not isinstance(keys, list) or len(keys) > MAX_KEYS:
                raise ValueError("the key set has no usable 'keys' list")
        except Exception:  # keep the keys we already trust; take no new ones
            LOGGER.warning("the key set could not be refreshed", exc_info=True)
            return
        self._keys = keys
        self._fetched_at = now

    def _pick(self, alg: str, kid: str | None) -> Any | None:
        kty, curve = SUPPORTED_ALGORITHMS[alg]
        usable = [k for k in self._keys if _usable(k, alg, kty, curve)]
        if kid is not None:
            usable = [k for k in usable if k.get("kid") == kid]
        if len(usable) != 1:  # none, or ambiguous (no kid and several keys, or a duplicated kid)
            return None
        key = PyJWK.from_dict(usable[0], algorithm=alg).key
        if kty == "RSA" and getattr(key, "key_size", 0) < MIN_RSA_BITS:
            return None
        return key


def _usable(jwk: Any, alg: str, kty: str, curve: str | None) -> bool:
    if not isinstance(jwk, dict) or jwk.get("kty") != kty or "d" in jwk:
        return False  # a private part in a public key set is refused outright
    if curve is not None and jwk.get("crv") != curve:
        return False
    if jwk.get("use") not in (None, "sig"):
        return False
    ops = jwk.get("key_ops")
    if ops is not None and (not isinstance(ops, list) or "verify" not in ops):
        return False
    return jwk.get("alg") in (None, alg)
