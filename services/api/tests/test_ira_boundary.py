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
GATE = "app.application.measurement_gate"
MAY_USE_THE_MEASUREMENT = {
    "domain/effect_measurement.py",
    "application/effect_measurement.py",
    "infrastructure/persistence/ira.py",
    "commands/ira_measurement.py",
    "application/measurement_gate.py",
}
# The gate is the one door the recommendation feed and the contact record may use, and only these.
MAY_USE_THE_GATE = {
    "api/dependencies.py",
    "api/routes/recommendations.py",
    "api/routes/interactions.py",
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


def uses_the_gate(source: str) -> bool:
    return GATE in imported(source)


@pytest.mark.parametrize("path", sources(), ids=rel)
def test_only_the_two_routes_and_their_dependency_use_the_gate(path: Path) -> None:
    uses = uses_the_gate(path.read_text(encoding="utf-8-sig"))
    assert not uses or rel(path) in MAY_USE_THE_GATE, f"{rel(path)} must not use the gate"


def test_the_gate_offers_exactly_two_things_and_asks_for_no_more_than_a_person_id() -> None:
    tree = ast.parse((APP / "application" / "measurement_gate.py").read_text(encoding="utf-8"))
    gate = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "MeasurementGate")
    public = {
        n.name: [a.arg for a in n.args.args if a.arg != "self"]
        for n in gate.body
        if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")
    }
    assert public == {
        "recommendations_for": ["person_id", "items"],
        "note_contact": ["person_id"],
    }


def test_the_gate_reads_nothing_about_what_was_recommended_or_who_was_met() -> None:
    source = (APP / "application" / "measurement_gate.py").read_text(encoding="utf-8")
    own = {m for m in imported(source) if m.startswith("app.")}
    allowed = (
        "app.application.effect_measurement",
        "app.domain.effect_measurement",
        "app.infrastructure.persistence.ira",
        "app.settings",
    )
    assert own and all(m.startswith(allowed) for m in own), own


def test_the_routes_pass_the_gate_only_the_current_persons_id() -> None:
    calls: list[ast.Call] = []
    for name in ("recommendations", "interactions"):
        tree = ast.parse((APP / "api" / "routes" / f"{name}.py").read_text(encoding="utf-8-sig"))
        calls += [
            n
            for n in ast.walk(tree)
            if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute)
            and isinstance(n.func.value, ast.Name)
            and n.func.value.id == "measurement"
        ]
    assert sorted(c.func.attr for c in calls if isinstance(c.func, ast.Attribute)) == [
        "note_contact",
        "recommendations_for",
    ]
    for call in calls:
        first = call.args[0]
        assert isinstance(first, ast.Name) and first.id == "current_person_id"
        assert not call.keywords
    note = next(
        c for c in calls if isinstance(c.func, ast.Attribute) and c.func.attr == "note_contact"
    )
    assert len(note.args) == 1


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
