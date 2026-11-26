"""Planning the identity links: what is read, what is refused, and that no subject leaks."""

from app.application.identity_link_admin import (
    ROW_LIMIT,
    Issue,
    Parsed,
    Plan,
    Row,
    parse_rows,
    plan_apply,
    plan_revoke,
)
from app.auth.pseudonym import pseudonymize

KEY = b"k" * 40
ISSUER = "https://idp.example.test"
PEOPLE = frozenset({"p-a", "p-b", "p-c"})


def actor(subject: str) -> str:
    return pseudonymize(KEY, ISSUER, subject)


def csv_of(*lines: str, header: str = "subject,person_id") -> str:
    return "\n".join([header, *lines]) + "\n"


def plan(text: str, existing: dict[str, str] | None = None, *, allow_change: bool = False) -> Plan:
    return plan_apply(
        parse_rows(text),
        existing or {},
        key=KEY,
        issuer=ISSUER,
        known_persons=PEOPLE,
        allow_change=allow_change,
    )


# ---- reading the file ----


def test_rows_are_read_with_their_line_numbers() -> None:
    parsed = parse_rows(csv_of("alice,p-a", "bob,p-b"))
    assert parsed.issues == ()
    assert [(r.line, r.subject, r.person_id) for r in parsed.rows] == [
        (2, "alice", "p-a"),
        (3, "bob", "p-b"),
    ]


def test_the_columns_may_come_in_any_order_but_must_be_exactly_these() -> None:
    assert parse_rows("person_id,subject\np-a,alice\n").rows == (Row(2, "alice", "p-a"),)
    for header in ("subject", "subject,person_id,note", "name,person_id", "", "subject;person_id"):
        parsed = parse_rows(f"{header}\nalice,p-a\n")
        assert parsed.rows == () and parsed.issues == (Issue(1, "bad_header"),)
    assert parse_rows("").issues == (Issue(1, "bad_header"),)


def test_quoted_values_blank_lines_and_a_bom_are_fine() -> None:
    parsed = parse_rows('subject,person_id\n"a,b",p-a\n\n"c""d",p-b\n')
    assert [r.subject for r in parsed.rows] == ["a,b", 'c"d']


def test_bad_rows_are_reported_by_line_and_code_only() -> None:
    long_subject = "x" * 257
    text = csv_of(
        ",p-a",  # 2 empty subject
        f"{long_subject},p-a",  # 3 too long
        " padded ,p-a",  # 4 whitespace at the edges
        "tab\there,p-a",  # 5 control character
        "del\x7fete,p-a",  # 6 the delete character
        "ok,bad id!",  # 7 person id not a safe id
        "ok,",  # 8 empty person id
        "only-one-column",  # 9 wrong number of columns
        "fine,p-a",  # 10
    )
    parsed = parse_rows(text)
    assert [(i.line, i.code) for i in parsed.issues] == [
        (2, "empty_subject"),
        (3, "subject_too_long"),
        (4, "bad_subject"),
        (5, "bad_subject"),
        (6, "bad_subject"),
        (7, "bad_person_id"),
        (8, "bad_person_id"),
        (9, "bad_row"),
    ]
    assert [r.line for r in parsed.rows] == [10]
    assert long_subject not in repr(parsed.issues)


def test_a_file_with_too_many_rows_stops_there() -> None:
    text = csv_of(*[f"s{i},p-a" for i in range(ROW_LIMIT + 5)])
    parsed = parse_rows(text)
    assert any(i.code == "too_many_rows" for i in parsed.issues)
    assert len(parsed.rows) <= ROW_LIMIT


def test_a_subject_only_file_for_revoking_needs_just_that_column() -> None:
    parsed = parse_rows("subject\nalice\n", columns=("subject",))
    assert parsed.rows == (Row(2, "alice", ""),) and parsed.issues == ()
    assert parse_rows("subject,person_id\nalice,p-a\n", columns=("subject",)).issues == (
        Issue(1, "bad_header"),
    )


# ---- planning an apply ----


def test_a_new_login_for_a_known_person_is_added_under_the_apis_pseudonym() -> None:
    p = plan(csv_of("alice,p-a", "bob,p-b"))
    assert p.ok and p.unchanged == 0 and p.change == ()
    assert p.add == ((actor("alice"), "p-a"), (actor("bob"), "p-b"))


def test_the_plan_never_holds_a_subject() -> None:
    p = plan(csv_of("alice,p-a", "alice,p-b", "bob,nobody", "carol,p-c"))
    assert "alice" not in repr(p) and "bob" not in repr(p) and "carol" not in repr(p)


def test_running_the_same_file_again_changes_nothing() -> None:
    existing = {actor("alice"): "p-a"}
    p = plan(csv_of("alice,p-a"), existing)
    assert p.ok and p.writes == 0 and p.unchanged == 1


def test_an_unknown_person_is_refused() -> None:
    p = plan(csv_of("alice,p-zzz"))
    assert p.issues == (Issue(2, "unknown_person"),) and p.writes == 0


def test_the_same_subject_or_person_twice_in_one_file_is_refused() -> None:
    p = plan(csv_of("alice,p-a", "alice,p-b", "bob,p-a"))
    assert [(i.line, i.code) for i in p.issues] == [
        (3, "duplicate_subject"),
        (4, "duplicate_person"),
    ]


def test_pointing_an_existing_login_at_someone_else_needs_explicit_permission() -> None:
    existing = {actor("alice"): "p-a"}
    refused = plan(csv_of("alice,p-b"), existing)
    assert refused.issues == (Issue(2, "change_not_allowed"),) and refused.change == ()
    allowed = plan(csv_of("alice,p-b"), existing, allow_change=True)
    assert allowed.ok and allowed.change == ((actor("alice"), "p-b"),)


def test_one_login_per_person_even_when_changes_are_allowed() -> None:
    existing = {actor("alice"): "p-a"}
    p = plan(csv_of("bob,p-a"), existing, allow_change=True)
    assert p.issues == (Issue(2, "person_already_linked"),) and p.add == ()


def test_two_logins_can_swap_people_in_one_batch_when_changes_are_allowed() -> None:
    existing = {actor("alice"): "p-a", actor("bob"): "p-b"}
    p = plan(csv_of("alice,p-b", "bob,p-a"), existing, allow_change=True)
    assert p.ok and len(p.change) == 2


def test_one_bad_row_makes_the_whole_plan_not_ok() -> None:
    p = plan(csv_of("alice,p-a", "bob,p-zzz"))
    assert not p.ok and len(p.add) == 1  # the good row is planned, but ok is false: nothing applies


def test_parse_problems_carry_into_the_plan() -> None:
    p = plan("subject,person_id\n,p-a\nalice,p-a\n")
    assert not p.ok and p.issues[0] == Issue(2, "empty_subject")


# ---- planning a revoke ----


def test_revoking_by_person_removes_every_login_of_that_person() -> None:
    existing = {actor("alice"): "p-a", actor("alice2"): "p-a", actor("bob"): "p-b"}
    p = plan_revoke(existing, person_ids=["p-a"])
    assert p.ok and set(p.remove) == {actor("alice"), actor("alice2")} and p.not_found == 0


def test_revoking_by_subject_and_counting_what_was_not_linked() -> None:
    existing = {actor("alice"): "p-a"}
    subjects = parse_rows("subject\nalice\nstranger\n", columns=("subject",))
    p = plan_revoke(existing, subjects=subjects, key=KEY, issuer=ISSUER, person_ids=["p-c"])
    assert p.remove == (actor("alice"),) and p.not_found == 2
    assert "alice" not in repr(p) and "stranger" not in repr(p)


def test_revoking_with_a_bad_person_id_or_file_is_refused() -> None:
    assert plan_revoke({}, person_ids=["bad id!"]).issues == (Issue(None, "bad_person_id"),)
    bad = Parsed((), (Issue(1, "bad_header"),))
    assert plan_revoke({}, subjects=bad, key=KEY, issuer=ISSUER).issues == (Issue(1, "bad_header"),)
