"""Measuring whether recommendations start contact (IRA), with no personal behaviour log. Pure.

ADR-019, option B. For one person and one observation window it keeps only two yes/no facts: were
they shown recommendations, and did they record any contact. When the window closes those two
facts are added to a counter (arm x cohort x month) and the person's own record is dropped. What
may be read is the counters, with small cells hidden and no totals. Nothing here says who was
recommended, who contacted whom, or how any one person behaved. It is a reference figure, never
proof that the app caused anything.
"""

import hashlib
import hmac
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum
from uuid import UUID

from app.domain.enums import HireType

# Provisional, set by the user on 2026-11-28 until Privacy decides.
WINDOW_DAYS = 14
MIN_CELL = 10

PER_MILLE = 1000
MIN_KEY_BYTES = 32

NOT_PROOF = (
    "これは参考値です。アプリが原因で接触が増えたことの証明ではありません。"
    "参加者が少ない間は、偶然の差と区別できません。"
)
SMALL_CELLS = (
    f"{MIN_CELL} 人未満のセルは、人数も隠します。合計は出さず、個人別の記録は、誰にも読めません。"
)


class Arm(StrEnum):
    RECOMMENDED = "recommended"
    HOLDOUT = "holdout"


class Cohort(StrEnum):
    """Mid-career hires and new graduates are counted apart and never averaged together."""

    EXPERIENCED = "EXPERIENCED"
    GRADUATE = "GRADUATE"


def cohort_of(hire_type: HireType) -> Cohort | None:
    """None for anyone outside the two cohorts: they are not part of the measurement."""
    if hire_type is HireType.EXPERIENCED:
        return Cohort.EXPERIENCED
    if hire_type is HireType.GRADUATE:
        return Cohort.GRADUATE
    return None


def _require_key(key: bytes) -> None:
    if len(key) < MIN_KEY_BYTES:
        raise ValueError(f"the key must be at least {MIN_KEY_BYTES} bytes")


def pseudonym(key: bytes, person_id: UUID) -> str:
    """Stands in for the person in the window record. It cannot be reversed without the key."""
    _require_key(key)
    return hmac.new(key, b"ira-id:" + person_id.bytes, hashlib.sha256).hexdigest()[:32]


def arm_of(key: bytes, person_id: UUID, *, holdout_per_mille: int) -> Arm:
    """Decided by the key alone, so it is never stored and the same person always lands the same."""
    _require_key(key)
    if not 0 <= holdout_per_mille <= PER_MILLE:
        raise ValueError("holdout_per_mille must be between 0 and 1000")
    digest = hmac.new(key, b"ira-arm:" + person_id.bytes, hashlib.sha256).digest()
    bucket = int.from_bytes(digest[:8], "big") % PER_MILLE
    return Arm.HOLDOUT if bucket < holdout_per_mille else Arm.RECOMMENDED


POV = "all"


def period_of(day: date) -> str:
    """The month a window opened in, as stored. Reports may roll months up to the whole PoV."""
    return f"{day.year:04d}-{day.month:02d}"


@dataclass(frozen=True, slots=True)
class Window:
    """Two yes/no facts about one person for WINDOW_DAYS. Dropped when it closes."""

    person: str
    arm: Arm
    cohort: Cohort
    opened_on: date
    recommended: bool = False
    contacted: bool = False

    @property
    def closes_on(self) -> date:
        return self.opened_on + timedelta(days=WINDOW_DAYS)

    def is_open(self, today: date) -> bool:
        return self.opened_on <= today < self.closes_on

    def with_recommendation(self, today: date) -> "Window":
        if self.arm is not Arm.RECOMMENDED:
            raise ValueError("a person in the holdout arm is never shown recommendations")
        if not self.is_open(today):
            raise ValueError("the window is not open")
        return Window(self.person, self.arm, self.cohort, self.opened_on, True, self.contacted)

    def with_contact(self, today: date) -> "Window":
        """A contact outside the window is not counted; the window is returned as it was."""
        if not self.is_open(today):
            return self
        return Window(self.person, self.arm, self.cohort, self.opened_on, self.recommended, True)


@dataclass(frozen=True, slots=True)
class CellKey:
    arm: Arm
    cohort: Cohort
    period: str


@dataclass(frozen=True, slots=True)
class Cell:
    persons: int = 0
    contacted: int = 0


def add_closed(cells: Mapping[CellKey, Cell], window: Window) -> dict[CellKey, Cell]:
    """Fold a closed window into the counters. The window itself is then to be dropped.

    A window in the recommended arm in which nothing was ever shown is not counted: that person
    was not given recommendations, so they say nothing about the recommended arm.
    """
    result = dict(cells)
    if window.arm is Arm.RECOMMENDED and not window.recommended:
        return result
    key = CellKey(window.arm, window.cohort, period_of(window.opened_on))
    before = result.get(key, Cell())
    result[key] = Cell(before.persons + 1, before.contacted + (1 if window.contacted else 0))
    return result


def roll_up(cells: Mapping[CellKey, Cell]) -> dict[CellKey, Cell]:
    """Add every month together, per arm and cohort. Done before hiding, never after."""
    result: dict[CellKey, Cell] = {}
    for key, cell in cells.items():
        whole = CellKey(key.arm, key.cohort, POV)
        before = result.get(whole, Cell())
        result[whole] = Cell(before.persons + cell.persons, before.contacted + cell.contacted)
    return result


def fold(windows: Iterable[Window]) -> dict[CellKey, Cell]:
    cells: dict[CellKey, Cell] = {}
    for window in windows:
        cells = add_closed(cells, window)
    return cells


@dataclass(frozen=True, slots=True)
class ReportCell:
    """None means hidden. A hidden number is never replaced by zero."""

    arm: Arm
    cohort: Cohort
    period: str
    persons: int | None
    contacted: int | None


@dataclass(frozen=True, slots=True)
class Comparison:
    """Only where both arms show their numbers. Percentage points; a reference, not proof."""

    cohort: Cohort
    period: str
    difference_points: float


@dataclass(frozen=True, slots=True)
class Report:
    min_cell: int
    cells: tuple[ReportCell, ...]
    comparisons: tuple[Comparison, ...]
    notes: tuple[str, ...]


def _shown(cell: Cell, min_cell: int) -> tuple[int | None, int | None]:
    if cell.persons < min_cell:
        return None, None
    both_sides_large = cell.contacted >= min_cell and cell.persons - cell.contacted >= min_cell
    return cell.persons, cell.contacted if both_sides_large else None


def build_report(cells: Mapping[CellKey, Cell], *, min_cell: int = MIN_CELL) -> Report:
    """Small cells are hidden, and so is a count whose rest could be worked back from it.

    There are no totals and no per-person rows, so nothing hidden can be recovered by subtraction.
    """
    ordered = sorted(cells, key=lambda k: (k.period, k.cohort.value, k.arm.value))
    rows: list[ReportCell] = []
    visible: dict[CellKey, tuple[int, int]] = {}
    for key in ordered:
        persons, contacted = _shown(cells[key], min_cell)
        rows.append(ReportCell(key.arm, key.cohort, key.period, persons, contacted))
        if persons is not None and contacted is not None:
            visible[key] = (persons, contacted)
    comparisons: list[Comparison] = []
    for key in ordered:
        if key.arm is not Arm.RECOMMENDED or key not in visible:
            continue
        other = CellKey(Arm.HOLDOUT, key.cohort, key.period)
        if other not in visible:
            continue
        (rp, rc), (hp, hc) = visible[key], visible[other]
        comparisons.append(Comparison(key.cohort, key.period, round((rc / rp - hc / hp) * 100, 1)))
    return Report(min_cell, tuple(rows), tuple(comparisons), (NOT_PROOF, SMALL_CELLS))
