"""The DFI acceptance matrix must keep pointing at tests that exist."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
MATRIX = ROOT / "docs" / "testing" / "dfi-acceptance.md"
API_TESTS = Path(__file__).resolve().parent
WEB_TESTS = ROOT / "apps" / "web" / "tests"

BACKEND_REF = re.compile(r"`(test_\w+\.py)(?:::(test_\w+))?`")
WEB_REF = re.compile(
    r"`(dfi-(?:workspace|sources|tasks|delegation|analytics)\.test\.tsx)(?:::([^`]+))?`"
)
AT_ROW = re.compile(r"^\| (AT-DFI-\d{2}) \|(.*)$", re.MULTILINE)
DONE = ("✅", "🔶")


@pytest.fixture(scope="module")
def matrix() -> str:
    return MATRIX.read_text(encoding="utf-8")


def test_every_backend_reference_exists(matrix: str) -> None:
    refs = BACKEND_REF.findall(matrix)
    assert len(refs) >= 30
    missing = []
    for file_name, test_name in refs:
        path = API_TESTS / file_name
        if not path.is_file():
            missing.append(file_name)
        elif test_name and not re.search(
            rf"^\s*(?:async )?def {test_name}\b", path.read_text(encoding="utf-8"), re.MULTILINE
        ):
            missing.append(f"{file_name}::{test_name}")
    assert missing == []


def test_every_screen_reference_exists(matrix: str) -> None:
    refs = WEB_REF.findall(matrix)
    assert len(refs) >= 10
    missing = []
    for file_name, title in refs:
        path = WEB_TESTS / file_name
        if not path.is_file():
            missing.append(file_name)
        elif title and f'"{title}"' not in path.read_text(encoding="utf-8"):
            missing.append(f"{file_name}::{title}")
    assert missing == []


def test_all_thirty_two_acceptance_tests_are_listed_once() -> None:
    rows = AT_ROW.findall(MATRIX.read_text(encoding="utf-8"))
    assert [at for at, _ in rows] == [f"AT-DFI-{n:02d}" for n in range(1, 33)]


def test_a_row_marked_done_names_a_test(matrix: str) -> None:
    without_test = [
        at
        for at, cells in AT_ROW.findall(matrix)
        if any(mark in cells for mark in DONE)
        and not BACKEND_REF.search(cells)
        and not WEB_REF.search(cells)
    ]
    assert without_test == []


def test_a_row_marked_later_is_not_also_marked_done(matrix: str) -> None:
    both = [
        at
        for at, cells in AT_ROW.findall(matrix)
        if "⏳" in cells and any(mark in cells for mark in DONE)
    ]
    assert both == []
