"""Who is calling, as established by something other than the caller (ADR-016).

An Identity carries no role of any one context: a pseudonymous subject and the groups the identity
provider granted. Each context turns groups into its own roles through its own mapping.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol


class AuthenticationError(Exception):
    """One generic failure. Why a token was refused is never reported to the caller."""


@dataclass(frozen=True, slots=True)
class Identity:
    subject: str  # pseudonymous; the identity provider's own identifier never leaves app.auth
    groups: frozenset[str]


class Authenticator(Protocol):
    def authenticate(self, headers: Mapping[str, str]) -> Identity: ...


class RoleNotGrantedError(Exception):
    pass


class RoleChoiceRequiredError(Exception):
    pass


def granted_roles(groups: frozenset[str], mapping: Mapping[str, str]) -> frozenset[str]:
    return frozenset(mapping[g] for g in groups if g in mapping)


def choose_role(groups: frozenset[str], mapping: Mapping[str, str], requested: str | None) -> str:
    """A person may pick only among the roles they were granted, never a role they name."""
    granted = granted_roles(groups, mapping)
    if not granted:
        raise RoleNotGrantedError
    if requested:
        if requested not in granted:
            raise RoleNotGrantedError
        return requested
    if len(granted) > 1:
        raise RoleChoiceRequiredError
    return next(iter(granted))
