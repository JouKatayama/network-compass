import os
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path


def _load_env_local() -> None:
    env_file = Path(__file__).parent.parent / ".env.local"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        if key and key not in os.environ:
            os.environ[key] = value.strip()


_load_env_local()


def _optional_positive_int(name: str) -> int | None:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return None
    try:
        value = int(raw)
    except ValueError as error:
        raise ValueError(f"{name} must be an integer of 2 or more") from error
    if value < 2:
        raise ValueError(f"{name} must be an integer of 2 or more")
    return value


MIN_IRA_KEY_BYTES = 32


def _optional_per_mille(name: str) -> int | None:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return None
    try:
        value = int(raw)
    except ValueError as error:
        raise ValueError(f"{name} must be an integer between 0 and 1000") from error
    if not 0 <= value <= 1000:
        raise ValueError(f"{name} must be an integer between 0 and 1000")
    return value


AUTH_MODES = ("demo", "oidc")
DEFAULT_ALGORITHMS = ("RS256", "ES256")


def _auth_mode(name: str) -> str | None:
    raw = os.environ.get(name, "").strip().lower()
    if not raw:
        return None
    if raw not in AUTH_MODES:
        raise ValueError(f"{name} must be one of: {', '.join(AUTH_MODES)}")
    return raw


def _role_map(name: str) -> tuple[tuple[str, str], ...]:
    """'group=role,group=role' -> pairs. A malformed entry stops the start, never skipped."""
    raw = os.environ.get(name, "").strip()
    pairs = []
    for entry in (e.strip() for e in raw.split(",") if e.strip()):
        group, sep, role = entry.partition("=")
        if not sep or not group.strip() or not role.strip():
            raise ValueError(f"{name} entries must look like group=role")
        pairs.append((group.strip(), role.strip()))
    return tuple(pairs)


class ApiEnvironment(StrEnum):
    DEVELOPMENT = "development"
    TEST = "test"
    PRODUCTION = "production"


@dataclass(frozen=True, slots=True)
class ApiSettings:
    environment: ApiEnvironment = ApiEnvironment.DEVELOPMENT
    development_persona: str = "A001"
    cors_origins: tuple[str, ...] = ("http://localhost:3000",)
    # ADR-013 / DR-08: new TSTE scenarios (S6 first) are off unless explicitly enabled.
    tste_v3_scenarios: bool = False
    # ADR-015: the Capability Graph route exists only when this is on.
    tste_capability_graph: bool = False
    # ADR-024: review cycles (routes, and time slots on support requests) only when this is on.
    tste_review_cycles: bool = False
    # ADR-018: the DFI routes exist only when this is on.
    dfi: bool = False
    # ADR-018: the process analysis is a separate switch, off by default.
    dfi_analytics: bool = False
    # DR-29: the smallest cell the analysis may show. Unset until Privacy and the Data Owner decide.
    dfi_min_cell: int | None = None
    # ADR-021 S-3b: a file holding a read-only copy of the rules and the delegation ledger.
    # Unset means the synthetic copy. A file that cannot be read or checked stops the start.
    dfi_policy_file: str = ""
    # ADR-017: the TCI routes exist only when this is on.
    tci: bool = False
    # ADR-021 S-4b: the Learning Journal routes exist only when this is on.
    journal: bool = False
    # ADR-022 P-1: the Growth Studio routes exist only when this is on.
    growth: bool = False
    # ADR-016: how the callers of TSTE and DFI are identified. Unset means "demo" outside
    # production and "not configured" (everything refused) in production. Production never
    # accepts "demo".
    tste_auth: str | None = None
    dfi_auth: str | None = None
    tci_auth: str | None = None
    journal_auth: str | None = None
    growth_auth: str | None = None
    oidc_issuer: str = ""
    oidc_audience: str = ""
    # Where the provider publishes its signing keys. https only; unset means no verifier.
    oidc_jwks_url: str = ""
    oidc_algorithms: tuple[str, ...] = DEFAULT_ALGORITHMS
    # The token claim that lists the person's groups (some providers call it "roles").
    oidc_groups_claim: str = "groups"
    # A secret. Kept out of repr so it cannot reach a log line.
    oidc_pseudonym_key: str = field(default="", repr=False)
    # ADR-019: the secret that makes the measurement's pseudonyms and arms. A secret, so no repr.
    ira_key: str = field(default="", repr=False)
    # ADR-019: the share of participants who get no recommendations, in thousandths. No default:
    # it waits for the size of the PoV, and nobody is put into an arm until it is set.
    ira_holdout_per_mille: int | None = None
    # Which group of the identity provider grants which role in each context.
    tste_role_map: tuple[tuple[str, str], ...] = ()
    dfi_role_map: tuple[tuple[str, str], ...] = ()
    tci_role_map: tuple[tuple[str, str], ...] = ()
    journal_role_map: tuple[tuple[str, str], ...] = ()
    growth_role_map: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        for mode in (
            self.tste_auth,
            self.dfi_auth,
            self.tci_auth,
            self.journal_auth,
            self.growth_auth,
        ):
            if mode is not None and mode not in AUTH_MODES:
                raise ValueError(f"auth mode must be one of: {', '.join(AUTH_MODES)}")
            if mode == "demo" and self.environment is ApiEnvironment.PRODUCTION:
                raise ValueError("the demo identity cannot be enabled in production")
        if self.oidc_jwks_url and not self.oidc_jwks_url.startswith("https://"):
            raise ValueError("NETWORK_COMPASS_OIDC_JWKS_URL must be an https URL")
        if not 0 < len(self.oidc_groups_claim) <= 64:
            raise ValueError("NETWORK_COMPASS_OIDC_GROUPS_CLAIM must be 1 to 64 characters")
        if self.ira_key and len(self.ira_key.encode()) < MIN_IRA_KEY_BYTES:
            raise ValueError(f"NETWORK_COMPASS_IRA_KEY must be at least {MIN_IRA_KEY_BYTES} bytes")
        if self.ira_holdout_per_mille is not None and not 0 <= self.ira_holdout_per_mille <= 1000:
            raise ValueError("NETWORK_COMPASS_IRA_HOLDOUT_PER_MILLE must be between 0 and 1000")

    @classmethod
    def from_environment(cls) -> "ApiSettings":
        environment_value = os.environ.get(
            "NETWORK_COMPASS_ENVIRONMENT",
            ApiEnvironment.DEVELOPMENT.value,
        ).strip()
        try:
            environment = ApiEnvironment(environment_value)
        except ValueError as error:
            raise ValueError(
                "NETWORK_COMPASS_ENVIRONMENT must be development, test, or production"
            ) from error
        persona = os.environ.get("NETWORK_COMPASS_DEVELOPMENT_PERSONA", "A001").strip()
        if not persona:
            raise ValueError("NETWORK_COMPASS_DEVELOPMENT_PERSONA must not be empty")
        origins = tuple(
            origin.strip()
            for origin in os.environ.get(
                "NETWORK_COMPASS_CORS_ORIGINS",
                "http://localhost:3000",
            ).split(",")
            if origin.strip()
        )
        if not origins:
            raise ValueError("NETWORK_COMPASS_CORS_ORIGINS must contain at least one origin")
        return cls(
            environment=environment,
            development_persona=persona,
            cors_origins=origins,
            tste_v3_scenarios=os.environ.get("NETWORK_COMPASS_TSTE_V3_SCENARIOS", "")
            .strip()
            .lower()
            in ("1", "true", "yes", "on"),
            tste_capability_graph=os.environ.get("NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH", "")
            .strip()
            .lower()
            in ("1", "true", "yes", "on"),
            tste_review_cycles=os.environ.get("NETWORK_COMPASS_TSTE_REVIEW_CYCLES", "")
            .strip()
            .lower()
            in ("1", "true", "yes", "on"),
            dfi=os.environ.get("NETWORK_COMPASS_DFI", "").strip().lower()
            in ("1", "true", "yes", "on"),
            dfi_analytics=os.environ.get("NETWORK_COMPASS_DFI_ANALYTICS", "").strip().lower()
            in ("1", "true", "yes", "on"),
            dfi_min_cell=_optional_positive_int("NETWORK_COMPASS_DFI_MIN_CELL"),
            dfi_policy_file=os.environ.get("NETWORK_COMPASS_DFI_POLICY_FILE", "").strip(),
            tci=os.environ.get("NETWORK_COMPASS_TCI", "").strip().lower()
            in ("1", "true", "yes", "on"),
            journal=os.environ.get("NETWORK_COMPASS_JOURNAL", "").strip().lower()
            in ("1", "true", "yes", "on"),
            growth=os.environ.get("NETWORK_COMPASS_GROWTH", "").strip().lower()
            in ("1", "true", "yes", "on"),
            growth_auth=_auth_mode("NETWORK_COMPASS_GROWTH_AUTH"),
            growth_role_map=_role_map("NETWORK_COMPASS_GROWTH_ROLE_MAP"),
            journal_auth=_auth_mode("NETWORK_COMPASS_JOURNAL_AUTH"),
            journal_role_map=_role_map("NETWORK_COMPASS_JOURNAL_ROLE_MAP"),
            tste_auth=_auth_mode("NETWORK_COMPASS_TSTE_AUTH"),
            dfi_auth=_auth_mode("NETWORK_COMPASS_DFI_AUTH"),
            tci_auth=_auth_mode("NETWORK_COMPASS_TCI_AUTH"),
            oidc_issuer=os.environ.get("NETWORK_COMPASS_OIDC_ISSUER", "").strip(),
            oidc_audience=os.environ.get("NETWORK_COMPASS_OIDC_AUDIENCE", "").strip(),
            oidc_jwks_url=os.environ.get("NETWORK_COMPASS_OIDC_JWKS_URL", "").strip(),
            oidc_groups_claim=os.environ.get("NETWORK_COMPASS_OIDC_GROUPS_CLAIM", "").strip()
            or "groups",
            oidc_algorithms=tuple(
                a.strip()
                for a in os.environ.get("NETWORK_COMPASS_OIDC_ALGORITHMS", "").split(",")
                if a.strip()
            )
            or DEFAULT_ALGORITHMS,
            oidc_pseudonym_key=os.environ.get("NETWORK_COMPASS_OIDC_PSEUDONYM_KEY", "").strip(),
            ira_key=os.environ.get("NETWORK_COMPASS_IRA_KEY", "").strip(),
            ira_holdout_per_mille=_optional_per_mille("NETWORK_COMPASS_IRA_HOLDOUT_PER_MILLE"),
            tste_role_map=_role_map("NETWORK_COMPASS_TSTE_ROLE_MAP"),
            dfi_role_map=_role_map("NETWORK_COMPASS_DFI_ROLE_MAP"),
            tci_role_map=_role_map("NETWORK_COMPASS_TCI_ROLE_MAP"),
        )
