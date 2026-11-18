import os
from dataclasses import dataclass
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
    # ADR-018: the DFI routes exist only when this is on.
    dfi: bool = False
    # ADR-018: the process analysis is a separate switch, off by default.
    dfi_analytics: bool = False
    # DR-29: the smallest cell the analysis may show. Unset until Privacy and the Data Owner decide.
    dfi_min_cell: int | None = None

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
            dfi=os.environ.get("NETWORK_COMPASS_DFI", "").strip().lower()
            in ("1", "true", "yes", "on"),
            dfi_analytics=os.environ.get("NETWORK_COMPASS_DFI_ANALYTICS", "").strip().lower()
            in ("1", "true", "yes", "on"),
            dfi_min_cell=_optional_positive_int("NETWORK_COMPASS_DFI_MIN_CELL"),
        )
