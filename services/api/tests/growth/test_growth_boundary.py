"""The growth is its own bounded context, and nothing in it can carry a person's standing.

Boundary: only the standard library, pydantic and app.growth. Schema: no field for sharing,
scoring, ranking, tagging, skills or anything about another person.
"""

import ast
import enum
import inspect
import re
import sys
from pathlib import Path

import pytest
from pydantic import BaseModel

from app.growth.domain import governance, profile

ROOT = Path(__file__).resolve().parents[2] / "app" / "growth"
ALLOWED_THIRD_PARTY = {"pydantic"}
FORBIDDEN_TOKENS = {
    # sharing and audiences: this is for the member alone
    "share", "shared", "sharing", "visibility", "mentor", "manager", "team", "audience", "public",
    "recipient", "reviewer", "comment",
    # person-level scoring, ranking, inference
    "score", "rank", "ranking", "rating", "stars", "overall", "aptitude", "potential",
    "probability", "likelihood", "sentiment", "mood", "emotion", "personality", "skill", "tag",
    "category", "topic", "level", "progress", "streak", "badge",
    # relationship data
    "relationship", "strength", "interaction", "centrality", "influence", "contact",
}  # fmt: skip


def find_violations(source: str, filename: str = "<memory>") -> list[str]:
    violations: list[str] = []
    for node in ast.walk(ast.parse(source, filename=filename)):
        modules: list[str] = []
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            modules = [node.module]
        for module in modules:
            root = module.split(".")[0]
            ok = (
                root in sys.stdlib_module_names
                or root in ALLOWED_THIRD_PARTY
                or module == "app.growth"
                or module.startswith("app.growth.")
            )
            if not ok:
                violations.append(f"{filename}:{getattr(node, 'lineno', 0)} imports {module}")
        if isinstance(node, ast.Call):
            func = node.func
            name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
            if name in {"__import__", "import_module"}:
                violations.append(f"{filename}: dynamic import via {name}")
    return violations


def sources() -> list[Path]:
    return sorted(ROOT.rglob("*.py"))


def test_the_scan_is_not_vacuous() -> None:
    assert len(sources()) >= 7


@pytest.mark.parametrize("path", sources(), ids=lambda p: p.relative_to(ROOT).as_posix())
def test_the_growth_imports_only_the_standard_library_pydantic_and_itself(path: Path) -> None:
    assert find_violations(path.read_text(encoding="utf-8-sig"), path.name) == []


@pytest.mark.parametrize(
    ("source", "flagged"),
    [
        ("from app.tste.domain.models import Task", True),
        ("from app.tci.domain.models import Source", True),
        ("from app.dfi.domain.flow import submit", True),
        ("import app.infrastructure.persistence.models", True),
        ("from app.domain.entities import Person", True),
        ("import sqlalchemy", True),
        ("from fastapi import APIRouter", True),
        ("__import__('app.tste')", True),
        ("import hashlib\nfrom datetime import date", False),
        ("from pydantic import BaseModel", False),
        ("from app.growth.domain.profile import GrowthProfile", False),
    ],
)
def test_the_detector_flags_other_contexts_and_only_those(source: str, flagged: bool) -> None:
    assert bool(find_violations(source)) is flagged


def tokens(name: str) -> set[str]:
    return set(re.split(r"[_\W]+", name.lower())) - {""}


def models() -> list[type[BaseModel]]:
    found = []
    for module in (profile, governance):
        for _, member in inspect.getmembers(module, inspect.isclass):
            if (
                issubclass(member, BaseModel)
                and member.__module__ == module.__name__
                and member is not BaseModel
            ):
                found.append(member)
    return found


def test_no_field_can_hold_a_share_a_score_a_tag_or_a_person_other_than_the_writer() -> None:
    names = {m.__name__ for m in models()}
    assert {"GrowthProfile", "ProfileBody", "GrowthExport", "GrowthView"} <= names
    bad = [
        f"{m.__name__}.{field}"
        for m in models()
        for field in m.model_fields
        if tokens(field) & FORBIDDEN_TOKENS
    ]
    assert bad == []


def test_no_enum_value_or_action_names_a_role_that_could_read_it() -> None:
    values = [
        v.value
        for module in (profile, governance)
        for _, e in inspect.getmembers(module, inspect.isclass)
        if issubclass(e, enum.Enum) and e.__module__ == module.__name__
        for v in e
    ]
    assert not [v for v in values if tokens(str(v)) & FORBIDDEN_TOKENS]
    assert set(governance.GrowthRole) == {
        governance.GrowthRole.MEMBER,
        governance.GrowthRole.ADMIN,
    }
