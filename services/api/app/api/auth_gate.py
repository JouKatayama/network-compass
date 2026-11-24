"""Shared by the TSTE and DFI routes: turn a verified identity into a role, or refuse (ADR-016)."""

from collections.abc import Mapping

from fastapi import Request, status

from app.api.errors import ApiError
from app.auth.identity import (
    AuthenticationError,
    Identity,
    RoleChoiceRequiredError,
    RoleNotGrantedError,
    choose_role,
)


def authenticate(request: Request, *, prefix: str) -> Identity:
    """The identity comes from the authenticator alone. Nothing the caller names is used."""
    authenticator = getattr(request.app.state, "authenticator", None)
    if authenticator is None:
        raise ApiError(
            status.HTTP_401_UNAUTHORIZED,
            f"{prefix}_AUTH_NOT_CONFIGURED",
            "Authentication is not configured for this environment.",
        )
    try:
        identity: Identity = authenticator.authenticate(request.headers)
    except AuthenticationError:
        raise ApiError(
            status.HTTP_401_UNAUTHORIZED, "AUTHENTICATION_REQUIRED", "Authentication is required."
        ) from None
    return identity


def pick_role(
    identity: Identity, mapping: Mapping[str, str], requested: str | None, *, prefix: str
) -> str:
    """A role named by the caller counts only if the identity provider granted it."""
    try:
        return choose_role(identity.groups, mapping, requested)
    except RoleNotGrantedError:
        raise ApiError(
            status.HTTP_403_FORBIDDEN,
            f"{prefix}_ROLE_NOT_GRANTED",
            "This identity has not been granted that role.",
        ) from None
    except RoleChoiceRequiredError:
        raise ApiError(
            status.HTTP_400_BAD_REQUEST,
            f"{prefix}_ROLE_REQUIRED",
            "Several roles are granted; choose one.",
        ) from None
