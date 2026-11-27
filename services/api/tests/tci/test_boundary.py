"""TCI is its own bounded context: it reads nothing from TSTE, DFI, Network or the database layer.

An allowlist: only the standard library, pydantic and app.tci itself. The seams between contexts
are checked by tests/test_context_boundaries.py; this one checks the inside of the package.
"""

import ast
import sys
from pathlib import Path

import pytest

TCI_ROOT = Path(__file__).resolve().parents[2] / "app" / "tci"
ALLOWED_THIRD_PARTY = {"pydantic"}
FORBIDDEN_CALLS = {"__import__", "import_module"}
# Nothing that stores, sends or learns from what a person looked at.
FORBIDDEN_WORDS = {"relationship_strength", "two_hop", "contact_history", "social_memory"}


def find_violations(source: str, filename: str = "<memory>") -> list[str]:
    violations: list[str] = []
    for node in ast.walk(ast.parse(source, filename=filename)):
        line = getattr(node, "lineno", 0)
        modules: list[str] = []
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            modules = [node.module]
        for module in modules:
            root = module.split(".")[0]
            allowed = (
                root in sys.stdlib_module_names
                or root in ALLOWED_THIRD_PARTY
                or module == "app.tci"
                or module.startswith("app.tci.")
            )
            if not allowed:
                violations.append(f"{filename}:{line} imports {module}")
        if isinstance(node, ast.Call):
            func = node.func
            name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
            if name in FORBIDDEN_CALLS:
                violations.append(f"{filename}:{line} dynamic import via {name}")
    return violations


def tci_sources() -> list[Path]:
    return sorted(TCI_ROOT.rglob("*.py"))


def test_tci_sources_exist() -> None:
    assert len(tci_sources()) >= 10, "boundary test would pass vacuously"


@pytest.mark.parametrize("path", tci_sources(), ids=lambda p: p.relative_to(TCI_ROOT).as_posix())
def test_tci_imports_only_the_standard_library_pydantic_and_itself(path: Path) -> None:
    assert find_violations(path.read_text(encoding="utf-8-sig"), path.name) == []


@pytest.mark.parametrize("path", tci_sources(), ids=lambda p: p.relative_to(TCI_ROOT).as_posix())
def test_tci_never_names_a_private_relationship_field(path: Path) -> None:
    text = path.read_text(encoding="utf-8-sig")
    assert [w for w in FORBIDDEN_WORDS if w in text] == []


@pytest.mark.parametrize(
    ("source", "flagged"),
    [
        ("from app.tste.domain.models import Task", True),
        ("from app.dfi.domain.flow import submit", True),
        ("import app.infrastructure.persistence.models", True),
        ("from app.domain.entities import Person", True),
        ("import sqlalchemy", True),
        ("from fastapi import APIRouter", True),
        ("__import__('app.tste')", True),
        ("importlib.import_module('app.tste')", True),
        ("import hashlib\nfrom datetime import date", False),
        ("from pydantic import BaseModel", False),
        ("from app.tci.domain.models import Source", False),
        ("import app.tci.domain.views", False),
    ],
)
def test_the_detector_flags_what_it_should_and_nothing_else(source: str, flagged: bool) -> None:
    assert bool(find_violations(source)) is flagged
