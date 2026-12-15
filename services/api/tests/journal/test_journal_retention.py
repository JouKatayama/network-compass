"""The retention command deletes journal entries by age only, and only when told to."""

import io
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.commands.journal_retention as command
from app.infrastructure.database import Base
from app.infrastructure.persistence.journal import SqlAlchemyJournalEntryStore
from app.journal.domain.entry import RETENTION_DAYS, JournalEntry

NOW = datetime(2026, 12, 15, 9, 0, tzinfo=UTC)
OPERATOR = "ops-hr-1"
SENTINEL = "SENTINEL-RETENTION-TEXT-3317"


def ago(days: float) -> datetime:
    return NOW - timedelta(days=days)


def entry(entry_id: str, touched: datetime) -> JournalEntry:
    return JournalEntry(
        entry_id=entry_id,
        entry_on=date(2026, 1, 1),
        learned=SENTINEL,
        next_step=None,
        created_at=touched,
        updated_at=touched,
    )


@pytest.fixture
def factory() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield sessionmaker(engine, expire_on_commit=False)
    engine.dispose()


def seed(factory: sessionmaker[Session]) -> None:
    with factory() as session:
        store = SqlAlchemyJournalEntryStore(session)
        store.put("member-a", entry("jr-old-a", ago(RETENTION_DAYS + 1)))
        store.put("member-b", entry("jr-old-b", ago(RETENTION_DAYS + 90)))
        store.put("member-a", entry("jr-edge", ago(RETENTION_DAYS - 0.01)))
        store.put("member-a", entry("jr-new", ago(1)))


def run(factory: sessionmaker[Session], *argv: Any) -> tuple[int, str]:
    out = io.StringIO()
    code = command.run(
        ["purge", *[str(a) for a in argv]], session_factory=factory, out=out, clock=lambda: NOW
    )
    return code, out.getvalue()


def remaining(factory: sessionmaker[Session], actor: str) -> set[str]:
    with factory() as session:
        return {e.entry_id for e in SqlAlchemyJournalEntryStore(session).list_for(actor)}


def test_the_default_is_the_provisional_year() -> None:
    assert RETENTION_DAYS == 365


def test_a_dry_run_counts_and_deletes_nothing(factory: sessionmaker[Session]) -> None:
    seed(factory)
    code, text = run(factory)
    assert code == 0
    assert "2 entries" in text and "dry run" in text
    assert remaining(factory, "member-a") == {"jr-old-a", "jr-edge", "jr-new"}
    assert remaining(factory, "member-b") == {"jr-old-b"}


def test_committing_needs_an_operator_and_deletes_only_what_is_older(
    factory: sessionmaker[Session],
) -> None:
    seed(factory)
    code, text = run(factory, "--commit")
    assert code == 1 and "--operator" in text
    assert remaining(factory, "member-b") == {"jr-old-b"}
    code, text = run(factory, "--commit", "--operator", OPERATOR)
    assert code == 0 and "deleted: 2 entries" in text
    assert remaining(factory, "member-a") == {"jr-edge", "jr-new"}
    assert remaining(factory, "member-b") == set()


def test_the_days_can_be_changed_but_not_below_one(factory: sessionmaker[Session]) -> None:
    seed(factory)
    assert run(factory, "--days", 0)[0] == 1
    assert "3 entries" in run(factory, "--days", 1)[1]
    assert "0 entries" in run(factory, "--days", 1000)[1]


def test_the_output_is_one_number_and_never_what_was_written(
    factory: sessionmaker[Session],
) -> None:
    seed(factory)
    for args in ((), ("--commit", "--operator", OPERATOR)):
        text = run(factory, *args)[1]
        assert SENTINEL not in text and "member-a" not in text and "jr-old" not in text
