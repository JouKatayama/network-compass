"""Plan changes to the identity links (ADR-016, DR-06c). Pure: no database, no output.

A row of the input pairs a real identifier (the identity provider's `sub`) with a person id. The
plan keeps only the pseudonym that the API will compute for that subject; the subject itself is
never stored, printed or put in a message. Problems are reported as a line number and a code.
"""

import csv
import io
import re
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, field

from app.auth.pseudonym import pseudonymize

ROW_LIMIT = 10_000
MAX_SUBJECT_CHARS = 256  # the same bound the token check applies to `sub`
PERSON_ID = re.compile(r"^[A-Za-z0-9_.:@\-]{1,64}$")
OPERATOR = re.compile(r"^[A-Za-z0-9_.:@\-]{1,64}$")
SUBJECT_COLUMNS = ("subject", "person_id")


@dataclass(frozen=True, slots=True)
class Issue:
    line: int | None
    code: str


@dataclass(frozen=True, slots=True)
class Row:
    line: int
    subject: str
    person_id: str


@dataclass(frozen=True, slots=True)
class Parsed:
    rows: tuple[Row, ...]
    issues: tuple[Issue, ...]


def _bad_subject(subject: str) -> str | None:
    if not subject:
        return "empty_subject"
    if len(subject) > MAX_SUBJECT_CHARS:
        return "subject_too_long"
    # Whitespace at the edges would give a pseudonym the token never produces: a silent miss.
    if subject != subject.strip() or any(ord(c) < 32 or ord(c) == 127 for c in subject):
        return "bad_subject"
    return None


def parse_rows(text: str, *, columns: tuple[str, ...] = SUBJECT_COLUMNS) -> Parsed:
    """Read a CSV whose header is exactly `columns` (any order). Issues never quote the data."""
    reader = csv.reader(io.StringIO(text))
    try:
        header = next(reader, None)
    except csv.Error:
        return Parsed((), (Issue(1, "bad_csv"),))
    if header is None or sorted(h.strip() for h in header) != sorted(columns):
        return Parsed((), (Issue(1, "bad_header"),))
    index = {h.strip(): i for i, h in enumerate(header)}
    rows: list[Row] = []
    issues: list[Issue] = []
    try:
        for record in reader:
            line = reader.line_num
            if not record:
                continue
            if len(rows) + len(issues) >= ROW_LIMIT:
                issues.append(Issue(line, "too_many_rows"))
                break
            if len(record) != len(header):
                issues.append(Issue(line, "bad_row"))
                continue
            subject = record[index["subject"]]
            person = record[index["person_id"]] if "person_id" in index else ""
            problem = _bad_subject(subject)
            if problem is None and "person_id" in index and not PERSON_ID.match(person):
                problem = "bad_person_id"
            if problem is not None:
                issues.append(Issue(line, problem))
                continue
            rows.append(Row(line, subject, person))
    except csv.Error:
        issues.append(Issue(None, "bad_csv"))
    return Parsed(tuple(rows), tuple(issues))


@dataclass(frozen=True, slots=True)
class Plan:
    add: tuple[tuple[str, str], ...] = ()  # (actor pseudonym, person id)
    change: tuple[tuple[str, str], ...] = ()
    unchanged: int = 0
    remove: tuple[str, ...] = ()  # actor pseudonyms
    not_found: int = 0
    issues: tuple[Issue, ...] = field(default_factory=tuple)

    @property
    def ok(self) -> bool:
        return not self.issues

    @property
    def writes(self) -> int:
        return len(self.add) + len(self.change) + len(self.remove)


def plan_apply(
    parsed: Parsed,
    existing: Mapping[str, str],
    *,
    key: bytes,
    issuer: str,
    known_persons: Collection[str],
    allow_change: bool,
) -> Plan:
    issues = list(parsed.issues)
    seen_actor: dict[str, int] = {}
    seen_person: dict[str, int] = {}
    wanted: list[tuple[int, str, str]] = []
    for row in parsed.rows:
        actor = pseudonymize(key, issuer, row.subject)
        if row.person_id not in known_persons:
            issues.append(Issue(row.line, "unknown_person"))
            continue
        if actor in seen_actor:
            issues.append(Issue(row.line, "duplicate_subject"))
            continue
        if row.person_id in seen_person:
            issues.append(Issue(row.line, "duplicate_person"))
            continue
        seen_actor[actor] = row.line
        seen_person[row.person_id] = row.line
        wanted.append((row.line, actor, row.person_id))

    final = dict(existing)
    final.update({actor: person for _, actor, person in wanted})
    holders: dict[str, int] = {}
    for person in final.values():
        holders[person] = holders.get(person, 0) + 1

    add: list[tuple[str, str]] = []
    change: list[tuple[str, str]] = []
    unchanged = 0
    for line, actor, person in wanted:
        if holders[person] > 1:  # one login per person
            issues.append(Issue(line, "person_already_linked"))
        elif actor not in existing:
            add.append((actor, person))
        elif existing[actor] == person:
            unchanged += 1
        elif allow_change:
            change.append((actor, person))
        else:
            issues.append(Issue(line, "change_not_allowed"))
    issues.sort(key=lambda i: (i.line is None, i.line or 0, i.code))
    return Plan(tuple(add), tuple(change), unchanged, (), 0, tuple(issues))


def plan_revoke(
    existing: Mapping[str, str],
    *,
    person_ids: Iterable[str] = (),
    subjects: Parsed | None = None,
    key: bytes = b"",
    issuer: str = "",
) -> Plan:
    issues: list[Issue] = []
    targets: set[str] = set()
    not_found = 0
    for person in dict.fromkeys(person_ids):
        if not PERSON_ID.match(person):
            issues.append(Issue(None, "bad_person_id"))
            continue
        hits = [actor for actor, linked in existing.items() if linked == person]
        targets.update(hits)
        not_found += 0 if hits else 1
    if subjects is not None:
        issues.extend(subjects.issues)
        for row in subjects.rows:
            actor = pseudonymize(key, issuer, row.subject)
            if actor in existing:
                targets.add(actor)
            else:
                not_found += 1
    return Plan(remove=tuple(sorted(targets)), not_found=not_found, issues=tuple(issues))
