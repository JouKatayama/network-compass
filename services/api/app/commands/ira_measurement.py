"""Run the recommendation-effect measurement by hand (ADR-019, option B), as the PoV operator.

    python -m app.commands.ira_measurement register --file people.csv [--commit --operator ID]
    python -m app.commands.ira_measurement revoke   --file people.csv [--commit --operator ID]
    python -m app.commands.ira_measurement status
    python -m app.commands.ira_measurement close    [--commit --operator ID]
    python -m app.commands.ira_measurement report   [--by-month]
    python -m app.commands.ira_measurement purge    [--include-counters] [--commit --operator ID]

The input is a CSV with one column, `person_id`, of people who agreed through the HR form. It is
read from outside the repository, and no person id or pseudonym is ever printed. Nothing is written
without --commit, and one commit is one transaction. The report always hides small cells; there is
no option to lower that, and until verified identity exists (DR-06) this command is the only way to
read the counters.
"""

import argparse
import csv
import io
import logging
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import TextIO
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.application.effect_measurement import EffectMeasurement, Registration
from app.domain.effect_measurement import MIN_KEY_BYTES, Report, ReportCell
from app.domain.enums import HireType
from app.infrastructure.database import create_database_engine, create_session_factory
from app.infrastructure.persistence.ira import SqlAlchemyIraStore
from app.infrastructure.persistence.models import PersonRecord
from app.settings import ApiSettings

MAX_FILE_BYTES = 2 * 1024 * 1024
ROW_LIMIT = 10_000
EXIT_OK, EXIT_USAGE, EXIT_REFUSED = 0, 1, 2
APP_ROOT = Path(__file__).resolve().parents[2]
OPERATOR_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.:@-")
HIDDEN = "(非表示)"

log = logging.getLogger("app.commands.ira_measurement")


class UsageError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class Issue:
    line: int | None
    code: str


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m app.commands.ira_measurement",
        description="Recommendation-effect measurement. Dry run unless --commit.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def commit_options(p: argparse.ArgumentParser) -> None:
        p.add_argument("--commit", action="store_true", help="write (the default is a dry run)")
        p.add_argument("--operator", help="who runs this: an id of letters, digits, _.:@-")

    for name, text in (
        ("register", "register the people in a CSV who agreed to take part"),
        ("revoke", "remove people who withdrew; an open window is dropped, not counted"),
    ):
        p = sub.add_parser(name, help=text)
        p.add_argument("--file", required=True, type=Path)
        commit_options(p)
    sub.add_parser("status", help="counts only: participants, open and due windows")
    close = sub.add_parser("close", help="fold windows past their end into the counters")
    commit_options(close)
    purge = sub.add_parser("purge", help="end of the PoV: drop participants and open windows")
    purge.add_argument(
        "--include-counters",
        action="store_true",
        help="also delete the counters, which are the result and otherwise stay",
    )
    commit_options(purge)
    report = sub.add_parser("report", help="the counters, small cells hidden, no totals")
    report.add_argument("--by-month", action="store_true", help="by month, not the whole PoV")
    return parser


def _inside_a_repository(path: Path) -> bool:
    resolved = path.resolve()
    if APP_ROOT in resolved.parents:
        return True
    return any((parent / ".git").exists() for parent in resolved.parents)


def _read(path: Path) -> str:
    if _inside_a_repository(path):
        raise UsageError("the input file must be outside the repository and the application folder")
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            raise UsageError("the input file is too large")
        return path.read_bytes().decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise UsageError("the input file is not UTF-8") from error
    except OSError as error:
        raise UsageError("the input file could not be read") from error


def parse_people(text: str) -> tuple[list[tuple[int, UUID]], list[Issue]]:
    """A CSV whose only column is person_id. An issue names a line and a code, never the value."""
    reader = csv.reader(io.StringIO(text))
    issues: list[Issue] = []
    people: list[tuple[int, UUID]] = []
    try:
        header = next(reader, None)
        if header is None or [h.strip() for h in header] != ["person_id"]:
            return [], [Issue(1, "bad_header")]
        for record in reader:
            if not record:
                continue
            if len(people) + len(issues) >= ROW_LIMIT:
                issues.append(Issue(reader.line_num, "too_many_rows"))
                break
            if len(record) != 1:
                issues.append(Issue(reader.line_num, "bad_row"))
                continue
            try:
                people.append((reader.line_num, UUID(record[0].strip())))
            except ValueError:
                issues.append(Issue(reader.line_num, "bad_person_id"))
    except csv.Error:
        issues.append(Issue(None, "bad_csv"))
    return people, issues


def _operator(args: argparse.Namespace) -> str | None:
    if not getattr(args, "commit", False):
        return None
    operator = args.operator or ""
    if not 0 < len(operator) <= 64 or not set(operator) <= OPERATOR_CHARS:
        raise UsageError("--commit needs --operator, an id of letters, digits, _.:@-")
    return str(operator)


def _service(settings: ApiSettings, session: Session) -> EffectMeasurement:
    key = settings.ira_key.encode()
    if len(key) < MIN_KEY_BYTES:
        raise UsageError(f"NETWORK_COMPASS_IRA_KEY of at least {MIN_KEY_BYTES} bytes is required")
    return EffectMeasurement(
        SqlAlchemyIraStore(session), key=key, holdout_per_mille=settings.ira_holdout_per_mille
    )


def _show_issues(out: TextIO, issues: Sequence[Issue]) -> None:
    for issue in issues:
        where = "input" if issue.line is None else f"line {issue.line}"
        print(f"  {where}: {issue.code}", file=out)


def _settle(
    session: Session,
    out: TextIO,
    *,
    operator: str | None,
    issues: Sequence[Issue],
    writes: int,
    done: str,
    action: Callable[[], None],
) -> int:
    _show_issues(out, issues)
    if issues:
        print("nothing written: fix the problems above first.", file=out)
        return EXIT_REFUSED
    if operator is None:
        print("nothing written (dry run). Add --commit --operator <id> to write.", file=out)
        return EXIT_OK
    if writes == 0:
        print("nothing to change.", file=out)
        return EXIT_OK
    try:
        action()
        session.commit()
    except Exception:
        session.rollback()
        print("nothing written: the database refused the change.", file=out)
        return EXIT_REFUSED
    log.info("operator %s: %s", operator, done)
    print(done, file=out)
    return EXIT_OK


def _people_with_hire_type(
    session: Session, people: list[tuple[int, UUID]]
) -> tuple[dict[UUID, HireType], list[Issue]]:
    ids = {person for _, person in people}
    found = dict(
        session.execute(
            select(PersonRecord.id, PersonRecord.hire_type).where(PersonRecord.id.in_(ids))
        )
        .tuples()
        .all()
    )
    missing = [Issue(line, "unknown_person") for line, person in people if person not in found]
    return found, missing


def _register(
    args: argparse.Namespace, settings: ApiSettings, session: Session, out: TextIO, now: datetime
) -> int:
    operator = _operator(args)
    service = _service(settings, session)
    people, issues = parse_people(_read(args.file))
    known, unknown = _people_with_hire_type(session, people)
    issues = [*issues, *unknown]
    unique = list(dict.fromkeys(person for _, person in people))
    added = already = 0
    first_line = {person: line for line, person in reversed(people)}
    to_check = [] if issues else unique
    for person in to_check:
        result = service.check_registration(person, known[person])
        if result is Registration.NOT_ELIGIBLE:
            issues.append(Issue(first_line[person], "not_eligible"))
        elif result is Registration.REGISTERED:
            added += 1
        else:
            already += 1
    print(
        f"register{'' if args.commit else ' (dry run)'}: {len(people)} rows read; "
        f"add {added}, already registered {already}, problems {len(issues)}",
        file=out,
    )

    def write() -> None:
        for person in unique:
            service.register(person, known[person], now)

    return _settle(
        session,
        out,
        operator=operator,
        issues=issues,
        writes=added,
        done=f"registered: added {added}, already registered {already}.",
        action=write,
    )


def _revoke(
    args: argparse.Namespace, settings: ApiSettings, session: Session, out: TextIO, now: datetime
) -> int:
    operator = _operator(args)
    service = _service(settings, session)
    people, issues = parse_people(_read(args.file))
    unique = list(dict.fromkeys(person for _, person in people))
    removed = 0 if issues else sum(1 for person in unique if service.is_registered(person))
    print(
        f"revoke{'' if args.commit else ' (dry run)'}: {len(people)} rows read; "
        f"remove {removed}, not registered {len(unique) - removed}, problems {len(issues)}",
        file=out,
    )

    def write() -> None:
        for person in unique:
            service.revoke(person)

    return _settle(
        session,
        out,
        operator=operator,
        issues=issues,
        writes=removed,
        done=f"revoked: removed {removed}, not registered {len(unique) - removed}.",
        action=write,
    )


def _status(settings: ApiSettings, session: Session, out: TextIO, today: date) -> int:
    status = _service(settings, session).status(today)
    print("participants:", file=out)
    for cohort, count in sorted(status.participants.items(), key=lambda kv: kv[0].value):
        print(f"  {cohort.value}: {count}", file=out)
    print(f"open windows: {status.open_windows}  due to close: {status.due_windows}", file=out)
    print(
        "holdout share: "
        + (
            "not set"
            if settings.ira_holdout_per_mille is None
            else f"{settings.ira_holdout_per_mille} per mille"
        ),
        file=out,
    )
    return EXIT_OK


def _close(
    args: argparse.Namespace, settings: ApiSettings, session: Session, out: TextIO, today: date
) -> int:
    operator = _operator(args)
    service = _service(settings, session)
    due = service.status(today).due_windows
    print(f"close{'' if args.commit else ' (dry run)'}: {due} windows are past their end", file=out)

    def write() -> None:
        service.close_due(today)

    return _settle(
        session,
        out,
        operator=operator,
        issues=[],
        writes=due,
        done=f"closed: {due} windows folded into the counters and dropped.",
        action=write,
    )


def _purge(args: argparse.Namespace, settings: ApiSettings, session: Session, out: TextIO) -> int:
    operator = _operator(args)
    service = _service(settings, session)
    pending = service.pending_purge(include_counters=args.include_counters)
    print(
        f"purge{'' if args.commit else ' (dry run)'}: participants {pending.participants}, "
        f"open windows {pending.windows} (dropped, not counted), "
        f"counters {pending.counters} ({'deleted' if args.include_counters else 'kept'})",
        file=out,
    )

    def write() -> None:
        service.purge(include_counters=args.include_counters)

    return _settle(
        session,
        out,
        operator=operator,
        issues=[],
        writes=pending.total,
        done=(
            f"purged: participants {pending.participants}, windows {pending.windows}, "
            f"counters {pending.counters}."
        ),
        action=write,
    )


def _cell_line(row: ReportCell) -> str:
    persons = HIDDEN if row.persons is None else str(row.persons)
    contacted = HIDDEN if row.contacted is None else str(row.contacted)
    return (
        f"  {row.period:<8} {row.cohort.value:<12} {row.arm.value:<12} "
        f"persons {persons}  contacted {contacted}"
    )


def print_report(report: Report, out: TextIO) -> None:
    print(
        f"report (cells under {report.min_cell} people are hidden; there are no totals):", file=out
    )
    if not report.cells:
        print("  no closed windows yet", file=out)
    for row in report.cells:
        print(_cell_line(row), file=out)
    for comparison in report.comparisons:
        print(
            f"  difference {comparison.period} {comparison.cohort.value}: "
            f"{comparison.difference_points:+.1f} points (recommended minus holdout)",
            file=out,
        )
    for note in report.notes:
        print(note, file=out)


def run(
    argv: Sequence[str],
    *,
    settings: ApiSettings,
    session_factory: sessionmaker[Session],
    out: TextIO,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> int:
    args = _parser().parse_args(list(argv))
    try:
        with session_factory() as session:
            now = clock()
            if args.command == "register":
                return _register(args, settings, session, out, now)
            if args.command == "revoke":
                return _revoke(args, settings, session, out, now)
            if args.command == "status":
                return _status(settings, session, out, now.date())
            if args.command == "close":
                return _close(args, settings, session, out, now.date())
            if args.command == "purge":
                return _purge(args, settings, session, out)
            print_report(_service(settings, session).report(by_month=args.by_month), out)
            return EXIT_OK
    except UsageError as error:
        print(f"error: {error}", file=out)
        return EXIT_USAGE


def main() -> None:
    engine = create_database_engine()
    code = run(
        sys.argv[1:],
        settings=ApiSettings.from_environment(),
        session_factory=create_session_factory(engine),
        out=sys.stdout,
    )
    engine.dispose()
    raise SystemExit(code)


if __name__ == "__main__":
    main()
