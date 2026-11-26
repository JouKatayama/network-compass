"""Load, revoke and list the links between a login and a person (ADR-016, DR-06c).

Run by the data owner, offline: `python -m app.commands.tste_identity_links apply --file links.csv
--dataset demo-five`. The input pairs a real identifier (the identity provider's `sub`) with a
person id. It is turned into the same pseudonym the API computes, and the subject is never stored,
printed or logged. Nothing is written without --commit, and a commit is one transaction.
"""

import argparse
import sys
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import TextIO
from uuid import uuid4

from sqlalchemy.orm import Session, sessionmaker

from app.application.identity_link_admin import (
    OPERATOR,
    Issue,
    Parsed,
    Plan,
    parse_rows,
    plan_apply,
    plan_revoke,
)
from app.auth.pseudonym import MIN_KEY_BYTES
from app.infrastructure.database import create_database_engine, create_session_factory
from app.infrastructure.persistence.tste_decisions import SqlAlchemyTsteAuditStore
from app.infrastructure.persistence.tste_identity import SqlAlchemyTsteIdentityLinkStore
from app.settings import ApiSettings
from app.tste.application.catalog import DEFAULT_CATALOG
from app.tste.domain.governance import Action, AuditEvent, AuditOutcome, TsteRole

MAX_FILE_BYTES = 2 * 1024 * 1024
EXIT_OK, EXIT_USAGE, EXIT_REFUSED = 0, 1, 2
APP_ROOT = Path(__file__).resolve().parents[2]


class UsageError(Exception):
    pass


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m app.commands.tste_identity_links",
        description="Manage the links between logins and people. Dry run unless --commit.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def commit_options(p: argparse.ArgumentParser) -> None:
        p.add_argument("--commit", action="store_true", help="write (the default is a dry run)")
        p.add_argument("--operator", help="who runs this: a pseudonym-style id, required to commit")

    apply = sub.add_parser("apply", help="add links from a CSV with columns subject,person_id")
    apply.add_argument("--file", required=True, type=Path)
    apply.add_argument("--dataset", required=True, help=f"one of: {', '.join(DEFAULT_CATALOG)}")
    apply.add_argument(
        "--allow-change", action="store_true", help="let an existing login point at another person"
    )
    commit_options(apply)

    revoke = sub.add_parser("revoke", help="remove links by person id and/or a CSV of subjects")
    revoke.add_argument("--person-id", action="append", default=[])
    revoke.add_argument("--file", type=Path, help="a CSV with a subject column")
    commit_options(revoke)

    sub.add_parser("list", help="show the person ids that are linked (no logins are shown)")
    return parser


def _inside_a_repository(path: Path) -> bool:
    resolved = path.resolve()
    if APP_ROOT in resolved.parents:
        return True
    return any((parent / ".git").exists() for parent in resolved.parents)


def _read(path: Path) -> str:
    # The file holds real identifiers: never keep it next to the code, where it could be committed.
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


def _key(settings: ApiSettings) -> bytes:
    key = settings.oidc_pseudonym_key.encode()
    if not settings.oidc_issuer or len(key) < MIN_KEY_BYTES:
        raise UsageError(
            "NETWORK_COMPASS_OIDC_ISSUER and a NETWORK_COMPASS_OIDC_PSEUDONYM_KEY of at least "
            f"{MIN_KEY_BYTES} bytes are required: the links must use the API's pseudonyms"
        )
    return key


def _operator(args: argparse.Namespace) -> str | None:
    if not args.commit:
        return None
    if not args.operator or not OPERATOR.match(args.operator):
        raise UsageError("--commit needs --operator, a pseudonym-style id (letters, digits, _.:@-)")
    return str(args.operator)


def _show_issues(out: TextIO, issues: Sequence[Issue]) -> None:
    for issue in issues:
        where = "input" if issue.line is None else f"line {issue.line}"
        print(f"  {where}: {issue.code}", file=out)


def _write(session: Session, plan: Plan, operator: str, now: datetime) -> None:
    links = SqlAlchemyTsteIdentityLinkStore(session)
    for actor, person in (*plan.add, *plan.change):
        links.put(actor, person, now)
    links.remove(list(plan.remove))
    # The audit store commits, which settles the links in the same transaction. No identifier of any
    # person goes in: who ran it, when, and how many (the table itself holds the pairs).
    SqlAlchemyTsteAuditStore(session).append(
        AuditEvent(
            event_id=f"audit-{uuid4().hex}",
            occurred_at=now,
            actor_role=TsteRole.ADMIN,
            actor_id=operator,
            action=Action.MANAGE_IDENTITY_LINKS,
            outcome=AuditOutcome.ALLOWED,
            detail=f"added-{len(plan.add)}_changed-{len(plan.change)}_revoked-{len(plan.remove)}",
        )
    )


def _finish(
    session: Session,
    plan: Plan,
    args: argparse.Namespace,
    out: TextIO,
    now: datetime,
    summary: str,
    done: str,
) -> int:
    print(summary, file=out)
    _show_issues(out, plan.issues)
    if not plan.ok:
        print("nothing written: fix the problems above first.", file=out)
        return EXIT_REFUSED
    operator = _operator(args)
    if operator is None:
        print("nothing written (dry run). Add --commit --operator <id> to write.", file=out)
        return EXIT_OK
    if plan.writes == 0:
        print("nothing to change.", file=out)
        return EXIT_OK
    try:
        _write(session, plan, operator, now)
    except Exception:
        session.rollback()
        print("nothing written: the database refused the change.", file=out)
        return EXIT_REFUSED
    print(done, file=out)
    return EXIT_OK


def _apply(
    args: argparse.Namespace, settings: ApiSettings, session: Session, out: TextIO, now: datetime
) -> int:
    entry = DEFAULT_CATALOG.get(args.dataset)
    if entry is None:
        raise UsageError(f"unknown dataset; use one of: {', '.join(DEFAULT_CATALOG)}")
    _operator(args)  # a wrong --operator is a usage error even in the dry run
    key = _key(settings)
    parsed = parse_rows(_read(args.file))
    links = SqlAlchemyTsteIdentityLinkStore(session)
    plan = plan_apply(
        parsed,
        links.all_links(),
        key=key,
        issuer=settings.oidc_issuer,
        known_persons={p.person_id for p in entry.build().persons},
        allow_change=args.allow_change,
    )
    count = len(parsed.rows)
    summary = (
        f"apply{'' if args.commit else ' (dry run)'}: {count} rows read; "
        f"add {len(plan.add)}, change {len(plan.change)}, unchanged {plan.unchanged}, "
        f"problems {len(plan.issues)}"
    )
    done = (
        f"applied: added {len(plan.add)}, changed {len(plan.change)}, unchanged {plan.unchanged}."
    )
    return _finish(session, plan, args, out, now, summary, done)


def _revoke(
    args: argparse.Namespace, settings: ApiSettings, session: Session, out: TextIO, now: datetime
) -> int:
    if not args.person_id and args.file is None:
        raise UsageError("give --person-id and/or --file")
    _operator(args)
    subjects: Parsed | None = None
    key = b""
    if args.file is not None:
        key = _key(settings)
        subjects = parse_rows(_read(args.file), columns=("subject",))
    plan = plan_revoke(
        SqlAlchemyTsteIdentityLinkStore(session).all_links(),
        person_ids=args.person_id,
        subjects=subjects,
        key=key,
        issuer=settings.oidc_issuer,
    )
    summary = (
        f"revoke{'' if args.commit else ' (dry run)'}: remove {len(plan.remove)}, "
        f"not linked {plan.not_found}, problems {len(plan.issues)}"
    )
    done = f"revoked: removed {len(plan.remove)}, not linked {plan.not_found}."
    return _finish(session, plan, args, out, now, summary, done)


def _list(session: Session, out: TextIO) -> int:
    rows = SqlAlchemyTsteIdentityLinkStore(session).links_with_time()
    print(f"{len(rows)} linked", file=out)
    for person, actor, created in rows:
        day = created.astimezone(UTC).date().isoformat()
        print(f"  {person}  {actor[:8]}...  {day}", file=out)
    return EXIT_OK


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
            if args.command == "list":
                return _list(session, out)
            now = clock()
            if args.command == "apply":
                return _apply(args, settings, session, out, now)
            return _revoke(args, settings, session, out, now)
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
