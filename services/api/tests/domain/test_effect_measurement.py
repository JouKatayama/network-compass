"""ADR-019 option B: counters without a personal log; small cells hidden; no totals."""

import dataclasses
import random
from datetime import date, timedelta
from uuid import UUID

import pytest

from app.domain.effect_measurement import (
    MIN_CELL,
    WINDOW_DAYS,
    Arm,
    Cell,
    CellKey,
    Cohort,
    Report,
    Window,
    add_closed,
    arm_of,
    build_report,
    cohort_of,
    fold,
    period_of,
    pseudonym,
    roll_up,
)
from app.domain.enums import HireType

KEY = b"k" * 32
OTHER_KEY = b"z" * 32
MONDAY = date(2026, 11, 23)
NOVEMBER = "2026-11"
FORBIDDEN = {
    "person", "people", "user", "name", "id", "pseudonym", "score", "rank", "ranking", "total",
    "overall", "who", "contact_with", "target",
}  # fmt: skip


def pid(n: int) -> UUID:
    return UUID(int=n)


def window(
    *, arm: Arm = Arm.RECOMMENDED, day: date = MONDAY, cohort: Cohort = Cohort.GRADUATE
) -> Window:
    return Window("p", arm, cohort, day)


def closed(arm: Arm, *, recommended: bool, contacted: bool, day: date = MONDAY) -> Window:
    w = window(arm=arm, day=day)
    if recommended:
        w = w.with_recommendation(day)
    if contacted:
        w = w.with_contact(day)
    return w


# ---- the constants the user set ----


def test_the_provisional_numbers_are_the_ones_the_user_gave() -> None:
    assert (WINDOW_DAYS, MIN_CELL) == (14, 10)


# ---- who someone is in the record, and which arm they are in ----


def test_the_pseudonym_is_stable_depends_on_the_key_and_is_not_the_id() -> None:
    a = pseudonym(KEY, pid(1))
    assert a == pseudonym(KEY, pid(1))
    assert a != pseudonym(OTHER_KEY, pid(1))
    assert a != pseudonym(KEY, pid(2))
    assert len(a) == 32 and str(pid(1)).replace("-", "") not in a


@pytest.mark.parametrize("short", [b"", b"x" * 31])
def test_a_short_key_is_refused(short: bytes) -> None:
    with pytest.raises(ValueError):
        pseudonym(short, pid(1))
    with pytest.raises(ValueError):
        arm_of(short, pid(1), holdout_per_mille=100)


def test_the_arm_is_decided_by_the_key_alone_so_it_is_always_the_same() -> None:
    first = [arm_of(KEY, pid(n), holdout_per_mille=300) for n in range(200)]
    assert first == [arm_of(KEY, pid(n), holdout_per_mille=300) for n in range(200)]
    assert first != [arm_of(OTHER_KEY, pid(n), holdout_per_mille=300) for n in range(200)]


def test_nobody_is_held_out_at_zero_and_everybody_at_a_thousand() -> None:
    assert {arm_of(KEY, pid(n), holdout_per_mille=0) for n in range(300)} == {Arm.RECOMMENDED}
    assert {arm_of(KEY, pid(n), holdout_per_mille=1000) for n in range(300)} == {Arm.HOLDOUT}


def test_the_share_held_out_is_about_what_was_asked() -> None:
    arms = [arm_of(KEY, pid(n), holdout_per_mille=200) for n in range(10_000)]
    share = arms.count(Arm.HOLDOUT) / len(arms)
    assert 0.18 < share < 0.22


@pytest.mark.parametrize("bad", [-1, 1001])
def test_a_share_outside_zero_to_a_thousand_is_refused(bad: int) -> None:
    with pytest.raises(ValueError):
        arm_of(KEY, pid(1), holdout_per_mille=bad)


def test_the_pseudonym_does_not_give_away_the_arm() -> None:
    held = [n for n in range(400) if arm_of(KEY, pid(n), holdout_per_mille=500) is Arm.HOLDOUT]
    kept = [n for n in range(400) if n not in held]
    assert held and kept

    def low(numbers: list[int]) -> float:
        return sum(int(pseudonym(KEY, pid(n))[0], 16) < 8 for n in numbers) / len(numbers)

    assert abs(low(held) - low(kept)) < 0.15


def test_the_pseudonym_and_the_arm_come_from_separate_derivations() -> None:
    import hashlib
    import hmac

    for n in range(5):
        arm_digest = hmac.new(KEY, b"ira-arm:" + pid(n).bytes, hashlib.sha256).hexdigest()
        assert pseudonym(KEY, pid(n)) != arm_digest[:32]
        assert not arm_digest.startswith(pseudonym(KEY, pid(n))[:8])


def test_only_the_two_cohorts_are_measured_and_they_are_kept_apart() -> None:
    assert cohort_of(HireType.EXPERIENCED) is Cohort.EXPERIENCED
    assert cohort_of(HireType.GRADUATE) is Cohort.GRADUATE
    assert cohort_of(HireType.OTHER) is None


# ---- the window ----


def test_a_window_is_open_for_fourteen_days_from_the_day_it_opens() -> None:
    w = window()
    assert w.closes_on == MONDAY + timedelta(days=14)
    assert not w.is_open(MONDAY - timedelta(days=1))
    assert w.is_open(MONDAY)
    assert w.is_open(MONDAY + timedelta(days=13))
    assert not w.is_open(MONDAY + timedelta(days=14))


def test_a_contact_inside_the_window_counts_and_one_outside_does_not() -> None:
    w = window()
    assert w.with_contact(MONDAY + timedelta(days=5)).contacted is True
    assert w.with_contact(MONDAY + timedelta(days=14)) == w
    assert w.with_contact(MONDAY - timedelta(days=1)) == w


def test_recommendations_are_recorded_only_for_the_recommended_arm_and_inside_the_window() -> None:
    assert window().with_recommendation(MONDAY).recommended is True
    with pytest.raises(ValueError):
        window(arm=Arm.HOLDOUT).with_recommendation(MONDAY)
    with pytest.raises(ValueError):
        window().with_recommendation(MONDAY + timedelta(days=20))


def test_a_window_holds_two_facts_and_no_one_else() -> None:
    names = {f.name for f in dataclasses.fields(Window)}
    assert names == {"person", "arm", "cohort", "opened_on", "recommended", "contacted"}


# ---- folding closed windows into counters ----


def test_closed_windows_are_added_to_their_arm_cohort_and_month() -> None:
    cells = fold(
        [
            closed(Arm.RECOMMENDED, recommended=True, contacted=True),
            closed(Arm.RECOMMENDED, recommended=True, contacted=False),
            closed(Arm.HOLDOUT, recommended=False, contacted=True),
        ]
    )
    assert cells[CellKey(Arm.RECOMMENDED, Cohort.GRADUATE, NOVEMBER)] == Cell(2, 1)
    assert cells[CellKey(Arm.HOLDOUT, Cohort.GRADUATE, NOVEMBER)] == Cell(1, 1)


def test_a_recommended_arm_window_in_which_nothing_was_shown_is_not_counted() -> None:
    assert fold([closed(Arm.RECOMMENDED, recommended=False, contacted=True)]) == {}


def test_the_month_is_the_one_the_window_opened_in_and_adding_leaves_the_input_alone() -> None:
    assert period_of(date(2026, 11, 29)) == NOVEMBER
    assert period_of(date(2026, 1, 1)) == "2026-01"
    before: dict[CellKey, Cell] = {}
    after = add_closed(
        before, closed(Arm.HOLDOUT, recommended=False, contacted=False, day=date(2026, 11, 26))
    )
    assert before == {} and list(after) == [CellKey(Arm.HOLDOUT, Cohort.GRADUATE, NOVEMBER)]


def test_months_roll_up_to_the_whole_pov_per_arm_and_cohort_and_never_across_them() -> None:
    cells = {
        CellKey(Arm.RECOMMENDED, Cohort.GRADUATE, "2026-10"): Cell(6, 2),
        CellKey(Arm.RECOMMENDED, Cohort.GRADUATE, "2026-11"): Cell(7, 3),
        CellKey(Arm.HOLDOUT, Cohort.GRADUATE, "2026-11"): Cell(5, 1),
        CellKey(Arm.RECOMMENDED, Cohort.EXPERIENCED, "2026-11"): Cell(4, 4),
    }
    assert roll_up(cells) == {
        CellKey(Arm.RECOMMENDED, Cohort.GRADUATE, "all"): Cell(13, 5),
        CellKey(Arm.HOLDOUT, Cohort.GRADUATE, "all"): Cell(5, 1),
        CellKey(Arm.RECOMMENDED, Cohort.EXPERIENCED, "all"): Cell(4, 4),
    }
    assert roll_up({}) == {}


def test_months_too_small_to_show_become_readable_once_they_are_added_up() -> None:
    months = {
        CellKey(Arm.RECOMMENDED, Cohort.GRADUATE, f"2026-{m:02d}"): Cell(9, 4) for m in (9, 10, 11)
    }
    by_month = build_report(months)
    assert all(row.persons is None for row in by_month.cells)
    whole = build_report(roll_up(months)).cells[0]
    assert (whole.persons, whole.contacted, whole.period) == (27, 12, "all")


def test_adding_up_never_lets_a_hidden_month_be_worked_back_from_the_whole() -> None:
    months = {
        CellKey(Arm.RECOMMENDED, Cohort.GRADUATE, "2026-10"): Cell(30, 12),
        CellKey(Arm.RECOMMENDED, Cohort.GRADUATE, "2026-11"): Cell(3, 1),
    }
    report = build_report(roll_up(months))
    assert [row.period for row in report.cells] == ["all"]


def test_the_two_cohorts_are_never_added_together() -> None:
    a = Window("a", Arm.HOLDOUT, Cohort.GRADUATE, MONDAY)
    b = Window("b", Arm.HOLDOUT, Cohort.EXPERIENCED, MONDAY)
    cells = fold([a, b])
    assert len(cells) == 2 and all(c.persons == 1 for c in cells.values())


# ---- what may be read ----


def cell(
    arm: Arm, persons: int, contacted: int, cohort: Cohort = Cohort.GRADUATE
) -> tuple[CellKey, Cell]:
    return CellKey(arm, cohort, NOVEMBER), Cell(persons, contacted)


def report_of(*pairs: tuple[CellKey, Cell]) -> Report:
    return build_report(dict(pairs))


def test_a_cell_with_fewer_than_ten_people_shows_nothing_not_even_how_many() -> None:
    row = report_of(cell(Arm.RECOMMENDED, 9, 5)).cells[0]
    assert (row.persons, row.contacted) == (None, None)


def test_ten_people_show_the_count_but_a_small_number_of_contacts_stays_hidden() -> None:
    row = report_of(cell(Arm.RECOMMENDED, 10, 3)).cells[0]
    assert (row.persons, row.contacted) == (10, None)


def test_a_count_whose_rest_is_small_is_hidden_too_so_it_cannot_be_worked_back() -> None:
    row = report_of(cell(Arm.RECOMMENDED, 40, 35)).cells[0]
    assert (row.persons, row.contacted) == (40, None)


def test_a_large_cell_shows_both_numbers() -> None:
    row = report_of(cell(Arm.RECOMMENDED, 40, 15)).cells[0]
    assert (row.persons, row.contacted) == (40, 15)


def test_the_boundary_is_exactly_ten_on_each_side() -> None:
    assert report_of(cell(Arm.RECOMMENDED, 20, 10)).cells[0].contacted == 10
    assert report_of(cell(Arm.RECOMMENDED, 20, 9)).cells[0].contacted is None
    assert report_of(cell(Arm.RECOMMENDED, 20, 11)).cells[0].contacted is None  # 20 - 11 = 9 left


def test_the_difference_is_given_only_where_both_arms_show_their_numbers() -> None:
    both = report_of(cell(Arm.RECOMMENDED, 100, 40), cell(Arm.HOLDOUT, 100, 20))
    assert [c.difference_points for c in both.comparisons] == [20.0]
    one_hidden = report_of(cell(Arm.RECOMMENDED, 100, 40), cell(Arm.HOLDOUT, 8, 4))
    assert one_hidden.comparisons == ()
    only_one = report_of(cell(Arm.RECOMMENDED, 100, 40))
    assert only_one.comparisons == ()


def test_a_lower_rate_in_the_recommended_arm_gives_a_negative_difference() -> None:
    r = report_of(cell(Arm.RECOMMENDED, 100, 20), cell(Arm.HOLDOUT, 100, 40))
    assert r.comparisons[0].difference_points == -20.0


def test_cohorts_are_compared_separately() -> None:
    r = report_of(
        cell(Arm.RECOMMENDED, 100, 40, Cohort.GRADUATE),
        cell(Arm.HOLDOUT, 100, 20, Cohort.GRADUATE),
        cell(Arm.RECOMMENDED, 100, 30, Cohort.EXPERIENCED),
        cell(Arm.HOLDOUT, 100, 30, Cohort.EXPERIENCED),
    )
    assert {(c.cohort, c.difference_points) for c in r.comparisons} == {
        (Cohort.GRADUATE, 20.0),
        (Cohort.EXPERIENCED, 0.0),
    }


def test_there_is_no_total_and_no_person_in_what_is_returned() -> None:
    names = {f.name for cls in (Report,) for f in dataclasses.fields(cls)}
    from app.domain.effect_measurement import Comparison, ReportCell

    for cls in (Report, ReportCell, Comparison):
        for f in dataclasses.fields(cls):
            names.add(f.name)
    assert not names & FORBIDDEN


def test_the_order_does_not_depend_on_how_the_counters_were_built() -> None:
    pairs = [
        cell(Arm.RECOMMENDED, 50, 20, Cohort.GRADUATE),
        cell(Arm.HOLDOUT, 50, 15, Cohort.GRADUATE),
        cell(Arm.RECOMMENDED, 50, 20, Cohort.EXPERIENCED),
    ]
    forward = build_report(dict(pairs))
    backward = build_report(dict(reversed(pairs)))
    assert forward == backward


def test_the_report_says_it_is_not_proof_and_that_small_cells_are_hidden() -> None:
    notes = " ".join(report_of(cell(Arm.RECOMMENDED, 12, 6)).notes)
    assert "証明ではありません" in notes
    assert "10 人未満のセルは、人数も隠します" in notes
    assert "合計は出さず" in notes


def test_whatever_the_counters_hold_no_shown_number_is_below_ten_or_leaves_a_rest_below_ten() -> (
    None
):
    rng = random.Random(7)
    for _ in range(300):
        cells = {
            CellKey(arm, Cohort.GRADUATE, f"2026-{w + 1:02d}"): Cell(p, rng.randint(0, p))
            for w in range(3)
            for arm in Arm
            for p in [rng.randint(0, 60)]
        }
        for row in build_report(cells).cells:
            if row.persons is not None:
                assert row.persons >= MIN_CELL
            if row.contacted is not None:
                assert row.persons is not None
                assert row.contacted >= MIN_CELL
                assert row.persons - row.contacted >= MIN_CELL


def test_a_hidden_number_is_none_and_never_zero() -> None:
    row = report_of(cell(Arm.HOLDOUT, 3, 0)).cells[0]
    assert row.persons is None and row.contacted is None
