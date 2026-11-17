"""The acceptance matrix must keep pointing at tests that exist (TSTE-008)."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
MATRIX = ROOT / "docs" / "testing" / "tste-acceptance.md"
API_TESTS = Path(__file__).resolve().parent
WEB_TESTS = ROOT / "apps" / "web" / "tests"
E2E_TESTS = ROOT / "tests" / "e2e"

BACKEND_REF = re.compile(r"`(test_\w+\.py)(?:::(test_\w+))?`")
WEB_REF = re.compile(r"`(tste-[\w-]+\.test\.tsx?)(?:::([^`]+))?`")
E2E_REF = re.compile(r"`(tste-[\w-]+\.spec\.ts)(?:::([^`]+))?`")
AT_ROW = re.compile(r"^\| (AT-\d{2}) \|(.*)$", re.MULTILINE)
GATE_ROW = re.compile(r"^\| (?:禁止データ|権限外|Hard 制約|自動人事)[^|]*\|(.*)$", re.MULTILINE)


@pytest.fixture(scope="module")
def matrix() -> str:
    return MATRIX.read_text(encoding="utf-8")


def test_matrix_exists_and_references_tests(matrix: str) -> None:
    assert len(BACKEND_REF.findall(matrix)) >= 40
    assert len(WEB_REF.findall(matrix)) >= 10


def test_every_backend_reference_exists(matrix: str) -> None:
    missing = []
    for file_name, test_name in BACKEND_REF.findall(matrix):
        path = API_TESTS / file_name
        if not path.is_file():
            missing.append(file_name)
        elif test_name and not re.search(
            rf"^\s*(?:async )?def {test_name}\b", path.read_text(encoding="utf-8"), re.MULTILINE
        ):
            missing.append(f"{file_name}::{test_name}")
    assert missing == []


def test_every_web_reference_exists(matrix: str) -> None:
    missing = []
    for file_name, title in WEB_REF.findall(matrix):
        path = WEB_TESTS / file_name
        if not path.is_file():
            missing.append(file_name)
        elif title and title not in path.read_text(encoding="utf-8"):
            missing.append(f"{file_name}::{title}")
    assert missing == []


def test_every_e2e_reference_exists(matrix: str) -> None:
    missing = []
    for file_name, title in E2E_REF.findall(matrix):
        path = E2E_TESTS / file_name
        if not path.is_file():
            missing.append(file_name)
        elif title and f'"{title}' not in path.read_text(encoding="utf-8"):
            missing.append(f"{file_name}::{title}")
    assert missing == []


def test_every_acceptance_test_has_backend_evidence(matrix: str) -> None:
    rows = {at: cells for at, cells in AT_ROW.findall(matrix)}
    assert sorted(rows) == [f"AT-{n:02d}" for n in range(1, 16)]
    without_evidence = [at for at, cells in rows.items() if not BACKEND_REF.search(cells)]
    assert without_evidence == []


def test_every_critical_gate_has_backend_evidence(matrix: str) -> None:
    rows = GATE_ROW.findall(matrix)
    assert len(rows) == 5
    assert all(BACKEND_REF.search(cells) for cells in rows)


def test_every_demo_event_is_traced(matrix: str) -> None:
    events = re.findall(r"^\| (E[1-5]) \|(.*)$", matrix, re.MULTILINE)
    assert [e for e, _ in events] == ["E1", "E2", "E3", "E4", "E5"]
    assert all(BACKEND_REF.search(cells) for _, cells in events)
    assert all(E2E_REF.search(cells) for _, cells in events)
