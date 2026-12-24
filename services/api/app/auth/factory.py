"""Build the OIDC authenticator from settings (ADR-016, stage 4)."""

from app.auth.identity import Authenticator
from app.auth.jwks import HttpJwksFetcher, JwksSignatureVerifier
from app.auth.oidc import OidcAuthenticator, OidcConfig
from app.auth.pseudonym import MIN_KEY_BYTES
from app.settings import ApiSettings


def build_authenticator(settings: ApiSettings) -> Authenticator | None:
    """None when no context asks for oidc or no key set URL is configured (nothing is accepted).

    A half-finished setup that does name a key set fails here, at start, rather than per request.
    """
    modes = (
        settings.tste_auth,
        settings.dfi_auth,
        settings.tci_auth,
        settings.journal_auth,
        settings.growth_auth,
    )
    if "oidc" not in modes or (not settings.oidc_jwks_url):
        return None
    key = settings.oidc_pseudonym_key.encode()
    if len(key) < MIN_KEY_BYTES:
        raise ValueError(f"NETWORK_COMPASS_OIDC_PSEUDONYM_KEY needs at least {MIN_KEY_BYTES} bytes")
    config = OidcConfig(
        issuer=settings.oidc_issuer,
        audience=settings.oidc_audience,
        allowed_algorithms=frozenset(settings.oidc_algorithms),
        pseudonym_key=key,
        groups_claim=settings.oidc_groups_claim,
    )
    verifier = JwksSignatureVerifier(
        HttpJwksFetcher(settings.oidc_jwks_url), algorithms=settings.oidc_algorithms
    )
    return OidcAuthenticator(config, verifier)
