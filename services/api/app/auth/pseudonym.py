"""A stable pseudonym for a person, from the identity provider's issuer and subject.

Keyed (HMAC-SHA256), so the pseudonym cannot be recomputed or reversed without the key, and the
real identifier is never stored by TSTE or DFI. The key lives in the secret store, not in code.
"""

import hashlib
import hmac

MIN_KEY_BYTES = 32


def pseudonymize(key: bytes, issuer: str, subject: str) -> str:
    if len(key) < MIN_KEY_BYTES:
        raise ValueError(f"the pseudonym key must be at least {MIN_KEY_BYTES} bytes")
    if not issuer or not subject:
        raise ValueError("an issuer and a subject are required")
    digest = hmac.new(key, f"{issuer}\n{subject}".encode(), hashlib.sha256).hexdigest()
    return f"u-{digest[:32]}"
