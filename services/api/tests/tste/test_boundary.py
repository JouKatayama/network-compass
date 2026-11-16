"""HC-T2: app/tste must not depend on relationship/interaction/recommendation code.

The rule is an allowlist: only the standard library, pydantic, and app.tste itself.
"""

import ast
import sys
from pathlib import Path

import pytest

TSTE_ROOT = Path(__file__).resolve().parents[2] / "app" / "tste"
ALLOWED_THIRD_PARTY = {"pydantic"}
FORBIDDEN_CALLS = {"__import__", "import_module"}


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
                or module == "app.tste"
                or module.startswith("app.tste.")
            )
            if not allowed:
                violations.append(f"{filename}:{line} imports {module}")
        if isinstance(node, ast.Call):
            func = node.func
            name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
            if name in FORBIDDEN_CALLS:
                violations.append(f"{filename}:{line} dynamic import via {name}")
    return violations


def tste_sources() -> list[Path]:
    return sorted(TSTE_ROOT.rglob("*.py"))


def test_tste_sources_exist() -> None:
    assert tste_sources(), "boundary test would pass vacuously"


@pytest.mark.parametrize("path", tste_sources(), ids=lambda p: str(p.relative_to(TSTE_ROOT)))
def test_tste_module_imports_only_allowlist(path: Path) -> None:
    assert find_violations(path.read_text(encoding="utf-8"), str(path)) == []


@pytest.mark.parametrize(
    "source",
    [
        "from app.domain.relationships import RelationshipProfile",
        "import app.domain.interactions",
        "from app.application.recommendations import RecommendationService",
        "from app.models.domain import DomainSchema",
        "from app.infrastructure.persistence.models import Base",
        "import sqlalchemy",
        "import importlib\nimportlib.import_module('app.domain.relationships')",
        "__import__('app.domain.relationships')",
    ],
)
def test_boundary_detector_flags_forbidden_dependencies(source: str) -> None:
    assert find_violations(source)


def test_boundary_detector_allows_permitted_imports() -> None:
    source = "\n".join(
        [
            "import json",
            "from datetime import date",
            "from pydantic import BaseModel",
            "from app.tste.domain.models import Project",
        ]
    )
    assert find_violations(source) == []


def test_tste_source_never_mentions_relationship_strength() -> None:
    for path in tste_sources():
        assert "relationship_strength" not in path.read_text(encoding="utf-8").lower(), path
