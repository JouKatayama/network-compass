"""ADR-019: the effect measurement stays a closed island. Nothing else may reach its records.

It is built without a read path through the API or the screens: until verified identity exists
(DR-06) the only way to read the counters is the offline command. These tests keep it that way, and
keep it out of the recommendation feed, the interaction log and every evaluation path (HC-R3/R4).
"""

import ast
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / "app"

MEASUREMENT_MODULES = (
    "app.domain.effect_measurement",
    "app.application.effect_measurement",
    "app.infrastructure.persistence.ira",
    "app.commands.ira_measurement",
)
RECORDS = ("IraParticipantRecord", "IraWindowRecord", "IraCounterRecord")
MAY_USE_THE_MEASUREMENT = {
    "domain/effect_measurement.py",
    "application/effect_measurement.py",
    "infrastructure/persistence/ira.py",
    "commands/ira_measurement.py",
}
# The records are declared with the other tables, and the store and the command are their users.
MAY_NAME_THE_RECORDS = {"infrastructure/persistence/models.py", "infrastructure/persistence/ira.py"}


def sources() -> list[Path]:
    return sorted(p for p in APP.rglob("*.py") if "__pycache__" not in p.parts)


def rel(path: Path) -> str:
    return path.relative_to(APP).as_posix()


def imported(source: str) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found.add(node.module)
            found |= {f"{node.module}.{alias.name}" for alias in node.names}
    return found


def reaches_the_measurement(source: str) -> bool:
    return any(m == target for m in imported(source) for target in MEASUREMENT_MODULES)


def test_the_scan_sees_the_measurement_modules() -> None:
    assert {rel(p) for p in sources()} >= MAY_USE_THE_MEASUREMENT


@pytest.mark.parametrize("path", sources(), ids=rel)
def test_only_the_measurement_itself_imports_the_measurement(path: Path) -> None:
    uses = reaches_the_measurement(path.read_text(encoding="utf-8-sig"))
    assert not uses or rel(path) in MAY_USE_THE_MEASUREMENT, (
        f"{rel(path)} must not import the effect measurement"
    )


@pytest.mark.parametrize("path", sources(), ids=rel)
def test_only_the_store_and_the_table_list_name_the_records(path: Path) -> None:
    text = path.read_text(encoding="utf-8-sig")
    if rel(path) in MAY_NAME_THE_RECORDS:
        return
    assert not any(record in text for record in RECORDS), f"{rel(path)} names an IRA record"


def test_no_api_route_and_no_recommendation_or_interaction_code_touches_it() -> None:
    watched = [
        p
        for p in sources()
        if rel(p).startswith("api/")
        or any(word in rel(p) for word in ("recommend", "interaction", "insight", "evaluation"))
    ]
    assert watched, "the scan found nothing to watch"
    for path in watched:
        text = path.read_text(encoding="utf-8-sig")
        assert not reaches_the_measurement(text), rel(path)
        assert "effect_measurement" not in text and "ira_" not in text, rel(path)


def test_the_pure_core_imports_nothing_that_stores_or_serves() -> None:
    core = (APP / "domain" / "effect_measurement.py").read_text(encoding="utf-8")
    modules = {m.split(".")[0] for m in imported(core)}
    assert modules <= {
        "hashlib",
        "hmac",
        "collections",
        "dataclasses",
        "datetime",
        "enum",
        "uuid",
        "app",
    }
    own = {m for m in imported(core) if m.startswith("app.")}
    assert all(m.startswith("app.domain.enums") for m in own)


@pytest.mark.parametrize(
    ("source", "flagged"),
    [
        ("from app.application.effect_measurement import EffectMeasurement", True),
        ("import app.infrastructure.persistence.ira", True),
        ("from app.infrastructure.persistence import ira", True),
        ("from app.infrastructure.persistence.tci import SqlAlchemyTciAuditStore", False),
        ("from app.domain.enums import HireType", False),
    ],
)
def test_the_detector_flags_an_import_of_the_measurement_and_only_that(
    source: str, flagged: bool
) -> None:
    assert reaches_the_measurement(source) is flagged
