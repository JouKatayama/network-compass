"""DR-19: one allowlist for who may import whom across bounded contexts.

Contexts: TSTE (app/tste), DFI (app/dfi), TCI (app/tci) and the Network side (everything else).
Each context also has thin adapters (an API route module, a persistence module, an offline command
named <context>_...) that may touch their own context and shared infrastructure, but never another
context. The per-context tests (tests/tste, tests/dfi, tests/tci) still check the stricter rule
inside each package; this one checks the seams between them.
"""

import ast
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / "app"

CONTEXTS = ("tste", "dfi", "tci")
# Composition roots wire the adapters together and may name every adapter, nothing deeper.
COMPOSITION_ROOTS = {"main.py", "api/router.py"}


def rel(path: Path) -> str:
    return path.relative_to(APP).as_posix()


def module_kind(module: str) -> str:
    """Which context a dotted module belongs to: 'tste', 'adapter:dfi', 'other', ..."""
    parts = module.split(".")
    if parts[0] != "app" or len(parts) < 2:
        return "external"
    for context in CONTEXTS:
        if parts[1] == context:
            return context
    if parts[1:3] == ["api", "routes"] and len(parts) > 3:
        for context in CONTEXTS:
            if parts[3] == context or parts[3].startswith(f"{context}_"):
                return f"adapter:{context}"
    if parts[1:3] == ["infrastructure", "persistence"] and len(parts) > 3:
        for context in CONTEXTS:
            if parts[3] == context or parts[3].startswith(f"{context}_"):
                return f"adapter:{context}"
    # An offline command of one context (python -m app.commands.tste_...) is that context's adapter.
    if parts[1] == "commands" and len(parts) > 2:
        for context in CONTEXTS:
            if parts[2].startswith(f"{context}_"):
                return f"adapter:{context}"
    return "other"


def file_kind(path: str) -> str:
    return module_kind("app." + path.removesuffix(".py").replace("/", "."))


def imported_modules(source: str) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found += [(node.lineno, alias.name) for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found.append((node.lineno, node.module))
            # `from app.api.routes import dfi` names a module through the package.
            found += [(node.lineno, f"{node.module}.{alias.name}") for alias in node.names]
    return found


def allowed_targets(path: str) -> set[str]:
    kind = file_kind(path)
    if path in COMPOSITION_ROOTS:
        return {"other", "external"} | {f"adapter:{c}" for c in CONTEXTS}
    if kind in CONTEXTS:
        return {kind, "external"}  # the stricter allowlist inside the package is tested there
    if kind.startswith("adapter:"):
        context = kind.split(":", 1)[1]
        return {"other", "external", context, kind}
    return {"other", "external"}  # the Network side


def violations(path: str, source: str) -> list[str]:
    allowed = allowed_targets(path)
    bad = []
    for line, module in imported_modules(source):
        target = module_kind(module)
        if target not in allowed:
            bad.append(f"{path}:{line} ({file_kind(path)}) imports {module} ({target})")
    return sorted(set(bad))


def sources() -> list[Path]:
    return sorted(p for p in APP.rglob("*.py") if "__pycache__" not in p.parts)


def test_the_scan_covers_every_context_and_both_adapter_kinds() -> None:
    kinds = {file_kind(rel(p)) for p in sources()}
    assert {"tste", "dfi", "tci", "adapter:tste", "adapter:dfi", "adapter:tci", "other"} <= kinds


@pytest.mark.parametrize("path", sources(), ids=rel)
def test_a_module_imports_only_what_its_context_allows(path: Path) -> None:
    assert violations(rel(path), path.read_text(encoding="utf-8-sig")) == []


@pytest.mark.parametrize(
    ("path", "source", "flagged"),
    [
        ("dfi/domain/x.py", "from app.tste.domain.models import Task", True),
        ("tste/domain/x.py", "import app.dfi.domain.flow", True),
        ("api/routes/dfi.py", "from app.tste.application.access import AccessGate", True),
        ("api/routes/tste.py", "from app.infrastructure.persistence.dfi import X", True),
        ("api/routes/dfi.py", "from app.api.routes import tste", True),
        (
            "infrastructure/persistence/dfi.py",
            "from app.infrastructure.persistence import tste_runs",
            True,
        ),
        ("application/people.py", "from app.dfi.domain.flow import submit", True),
        ("application/people.py", "from app.api.routes.dfi import router", True),
        ("domain/relationships.py", "from app.tste.domain.models import Task", True),
        ("tste/domain/x.py", "from app.tci.domain import y", True),
        ("dfi/domain/x.py", "from app.dfi.domain.flow import submit", False),
        ("api/routes/dfi.py", "from app.dfi.domain.flow import submit", False),
        ("api/routes/dfi.py", "from app.api.errors import ApiError", False),
        ("api/routes/tste.py", "from app.infrastructure.persistence.tste_runs import X", False),
        (
            "infrastructure/persistence/dfi.py",
            "from app.infrastructure.persistence.models import M",
            False,
        ),
        ("main.py", "from app.api.routes.dfi import router", False),
        ("main.py", "from app.api.routes.tste_graph import router", False),
        ("application/people.py", "from app.domain.enums import Visibility", False),
        ("commands/tste_identity_links.py", "from app.tste.domain.governance import Action", False),
        (
            "commands/tste_identity_links.py",
            "from app.infrastructure.persistence.tste_identity import Store",
            False,
        ),
        ("commands/tste_identity_links.py", "from app.dfi.domain.flow import submit", True),
        (
            "commands/tste_identity_links.py",
            "from app.infrastructure.persistence.dfi import X",
            True,
        ),
        ("commands/demo_reset.py", "from app.tste.domain.models import Task", True),
        ("commands/demo_reset.py", "from app.infrastructure.persistence.tste_runs import X", True),
        ("commands/dfi_something.py", "from app.tste.domain.models import Task", True),
        ("tci/domain/x.py", "from app.tste.domain.models import Task", True),
        ("tci/domain/x.py", "import app.dfi.domain.flow", True),
        ("tci/application/x.py", "from app.infrastructure.persistence.tci import X", True),
        ("api/routes/tci.py", "from app.tste.application.access import AccessGate", True),
        ("api/routes/tci.py", "from app.dfi.domain.flow import submit", True),
        ("api/routes/dfi.py", "from app.tci.application.service import ContextService", True),
        ("api/routes/tste.py", "from app.api.routes import tci", True),
        (
            "infrastructure/persistence/tci.py",
            "from app.infrastructure.persistence import dfi",
            True,
        ),
        ("application/people.py", "from app.tci.domain.context import build_brief", True),
        ("tci/domain/x.py", "from app.tci.domain.models import Source", False),
        ("api/routes/tci.py", "from app.tci.domain.views import BriefView", False),
        ("api/routes/tci.py", "from app.infrastructure.persistence.tci import X", False),
        ("api/routes/tci.py", "from app.api.auth_gate import authenticate", False),
        ("infrastructure/persistence/tci.py", "from app.tci.domain.governance import X", False),
        ("main.py", "from app.api.routes.tci import router", False),
    ],
)
def test_the_detector_flags_cross_context_imports_and_only_those(
    path: str, source: str, flagged: bool
) -> None:
    assert bool(violations(path, source)) is flagged


def test_a_composition_root_may_name_adapters_but_not_a_context_directly() -> None:
    assert violations("main.py", "from app.dfi.domain.flow import submit")
    assert violations("main.py", "from app.tste.domain.models import Task")
