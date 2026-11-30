"""Drop TCI reactions that have not been touched for a while (ADR-017, retention; provisional).

    python -m app.commands.tci_feedback_retention purge [--days N] [--commit --operator ID]

Run by an operator. It deletes by age only: it never reads who said what or about which item, and
prints one number. Nothing is deleted without --commit, and one commit is one transaction. The
default is RETENTION_DAYS, which stays a provisional figure until Privacy decides.
"""

import argparse
import logging
import sys
from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta
from typing import TextIO

from sqlalchemy.orm import Session, sessionmaker

from app.infrastructure.database import create_database_engine, create_session_factory
from app.infrastructure.persistence.tci import SqlAlchemyTciFeedbackStore
from app.tci.domain.preferences import RETENTION_DAYS

EXIT_OK, EXIT_USAGE, EXIT_REFUSED = 0, 1, 2
MIN_DAYS = 1
OPERATOR_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.:@-")

log = logging.getLogger("app.commands.tci_feedback_retention")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m app.commands.tci_feedback_retention",
        description="Delete TCI reactions older than a number of days. Dry run unless --commit.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    purge = sub.add_parser("purge", help="delete reactions not updated for --days days")
    purge.add_argument("--days", type=int, default=RETENTION_DAYS, help="default: %(default)s")
    purge.add_argument("--commit", action="store_true", help="delete (the default is a dry run)")
    purge.add_argument("--operator", help="who runs this: an id of letters, digits, _.:@-")
    return parser


def _purge(args: argparse.Namespace, session: Session, out: TextIO, now: datetime) -> int:
    if args.days < MIN_DAYS:
        print(f"error: --days must be at least {MIN_DAYS}", file=out)
        return EXIT_USAGE
    operator = args.operator or ""
    if args.commit and (not 0 < len(operator) <= 64 or not set(operator) <= OPERATOR_CHARS):
        print("error: --commit needs --operator, an id of letters, digits, _.:@-", file=out)
        return EXIT_USAGE
    cutoff = now - timedelta(days=args.days)
    store = SqlAlchemyTciFeedbackStore(session)
    due = store.count_older_than(cutoff)
    print(
        f"purge{'' if args.commit else ' (dry run)'}: {due} reactions not updated "
        f"for {args.days} days",
        file=out,
    )
    if not args.commit:
        print("nothing deleted (dry run). Add --commit --operator <id> to delete.", file=out)
        return EXIT_OK
    if due == 0:
        print("nothing to delete.", file=out)
        return EXIT_OK
    try:
        removed = store.delete_older_than(cutoff)
        session.commit()
    except Exception:
        session.rollback()
        print("nothing deleted: the database refused the change.", file=out)
        return EXIT_REFUSED
    log.info(
        "operator %s: deleted %d TCI reactions older than %d days", operator, removed, args.days
    )
    print(f"deleted: {removed} reactions.", file=out)
    return EXIT_OK


def run(
    argv: Sequence[str],
    *,
    session_factory: sessionmaker[Session],
    out: TextIO,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> int:
    args = _parser().parse_args(list(argv))
    with session_factory() as session:
        return _purge(args, session, out, clock())


def main() -> None:
    engine = create_database_engine()
    code = run(sys.argv[1:], session_factory=create_session_factory(engine), out=sys.stdout)
    engine.dispose()
    raise SystemExit(code)


if __name__ == "__main__":
    main()
