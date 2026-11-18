"""DFI is its own bounded context: it reads nothing from TSTE, Network or the database layer.

An allowlist, as for TSTE: only the standard library, pydantic, and app.dfi itself. The other
direction is covered by the TSTE test, whose allowlist does not contain app.dfi.
"""

import ast
import sys
from pathlib import Path

import pytest

DFI_ROOT = Path(__file__).resolve().parents[2] / "app" / "dfi"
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
                or module == "app.dfi"
                or module.startswith("app.dfi.")
            )
            if not allowed:
                violations.append(f"{filename}:{line} imports {module}")
        if isinstance(node, ast.Call):
            func = node.func
            name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
            if name in FORBIDDEN_CALLS:
                violations.append(f"{filename}:{line} dynamic import via {name}")
    return violations


def dfi_sources() -> list[Path]:
    return sorted(DFI_ROOT.rglob("*.py"))


def test_dfi_sources_exist() -> None:
    assert len(dfi_sources()) >= 6, "boundary test would pass vacuously"


@pytest.mark.parametrize("path", dfi_sources(), ids=lambda p: str(p.relative_to(DFI_ROOT)))
def test_dfi_module_imports_only_allowlist(path: Path) -> None:
    assert find_violations(path.read_text(encoding="utf-8"), str(path)) == []


@pytest.mark.parametrize(
    "source",
    [
        "from app.tste.domain.decision import DecisionRecord",
        "import app.tste",
        "from app.domain.relationships import RelationshipProfile",
        "from app.application.recommendations import RecommendationService",
        "from app.infrastructure.persistence.models import Base",
        "import sqlalchemy",
        "import importlib\nimportlib.import_module('app.tste.domain.decision')",
        "__import__('app.tste')",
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
            "from app.dfi.domain.policy import PolicySet",
        ]
    )
    assert find_violations(source) == []


def test_no_dfi_route_reaches_staffing_notification_or_approval_systems() -> None:
    # HTTP clients are already refused as imports by the allowlist above.
    terms = ("smtplib", "httpx", "urllib", "teams", "outlook", "power_automate", "webhook")
    for path in dfi_sources():
        text = path.read_text(encoding="utf-8").lower()
        assert not [t for t in terms if t in text], path


def test_dfi_source_never_mentions_the_network_relationship_vocabulary() -> None:
    for path in dfi_sources():
        text = path.read_text(encoding="utf-8").lower()
        for word in ("relationship_strength", "two_hop", "contact_history", "second_brain"):
            assert word not in text, (word, path)
