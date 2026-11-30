"""The retention command deletes reactions by age only, and only when told to."""

import io
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.commands.tci_feedback_retention as command
from app.infrastructure.database import Base
from app.infrastructure.persistence.models import TciFeedbackRecord, TciPreferenceRecord
from app.infrastructure.persistence.tci import SqlAlchemyTciFeedbackStore
from app.tci.domain.enums import ItemKind
from app.tci.domain.preferences import RETENTION_DAYS, FeedbackLabel

NOW = datetime(2026, 11, 30, 9, 0, tzinfo=UTC)
OPERATOR = "ops-pov-1"


def ago(days: float) -> datetime:
    return NOW - timedelta(days=days)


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
        store = SqlAlchemyTciFeedbackStore(session)
        store.put("member-a", "rec-old", FeedbackLabel.USEFUL, ago(RETENTION_DAYS + 1))
        store.put("member-b", "rec-old", FeedbackLabel.WRONG_INFO, ago(RETENTION_DAYS + 30))
        store.put("member-a", "rec-edge", FeedbackLabel.NOT_NEEDED, ago(RETENTION_DAYS - 0.01))
        store.put("member-a", "rec-new", FeedbackLabel.USEFUL, ago(1))
        session.add(
            TciPreferenceRecord(
                actor_id="member-a", shown_kinds=ItemKind.WORK.value, updated_at=ago(400)
            )
        )
        session.commit()


def run(factory: sessionmaker[Session], *argv: Any) -> tuple[int, str]:
    out = io.StringIO()
    code = command.run(
        ["purge", *[str(a) for a in argv]], session_factory=factory, out=out, clock=lambda: NOW
    )
    return code, out.getvalue()


def left(factory: sessionmaker[Session]) -> set[tuple[str, str]]:
    with factory() as session:
        return {
            (r.actor_id, r.recommendation_id) for r in session.scalars(select(TciFeedbackRecord))
        }


def test_the_default_period_is_the_provisional_ninety_days() -> None:
    default = command._parser().parse_args(["purge"]).days
    assert default == RETENTION_DAYS == 90


def test_a_dry_run_counts_and_deletes_nothing(factory: sessionmaker[Session]) -> None:
    seed(factory)
    code, out = run(factory)
    assert code == command.EXIT_OK
    assert "dry run" in out and "2 reactions" in out and "nothing deleted" in out
    assert len(left(factory)) == 4


def test_a_commit_deletes_only_what_is_older_than_the_period(
    factory: sessionmaker[Session],
) -> None:
    seed(factory)
    code, out = run(factory, "--commit", "--operator", OPERATOR)
    assert code == command.EXIT_OK and "deleted: 2 reactions" in out
    assert left(factory) == {("member-a", "rec-edge"), ("member-a", "rec-new")}


def test_it_prints_one_number_and_no_member_item_or_label(factory: sessionmaker[Session]) -> None:
    seed(factory)
    out = run(factory, "--commit", "--operator", OPERATOR)[1] + run(factory)[1]
    for word in ("member-a", "member-b", "rec-", "wrong_info", "useful", "not_needed"):
        assert word not in out


def test_display_choices_are_not_expired(factory: sessionmaker[Session]) -> None:
    seed(factory)
    run(factory, "--commit", "--operator", OPERATOR)
    with factory() as session:
        assert len(session.scalars(select(TciPreferenceRecord)).all()) == 1


def test_days_can_be_set_and_zero_or_negative_is_refused(factory: sessionmaker[Session]) -> None:
    seed(factory)
    assert run(factory, "--days", 0, "--commit", "--operator", OPERATOR)[0] == command.EXIT_USAGE
    assert run(factory, "--days", -5, "--commit", "--operator", OPERATOR)[0] == command.EXIT_USAGE
    assert len(left(factory)) == 4
    code, out = run(factory, "--days", 10, "--commit", "--operator", OPERATOR)
    assert code == command.EXIT_OK and "deleted: 3 reactions" in out
    assert left(factory) == {("member-a", "rec-new")}


def test_a_commit_needs_an_operator_of_the_right_form(factory: sessionmaker[Session]) -> None:
    seed(factory)
    for operator in ("", "has space", "x" * 65):
        code, out = run(factory, "--commit", "--operator", operator)
        assert code == command.EXIT_USAGE and "operator" in out
    assert run(factory, "--commit")[0] == command.EXIT_USAGE
    assert len(left(factory)) == 4


def test_nothing_due_is_not_an_error(factory: sessionmaker[Session]) -> None:
    code, out = run(factory, "--commit", "--operator", OPERATOR)
    assert code == command.EXIT_OK and "nothing to delete" in out


def test_a_failure_leaves_everything_as_it_was(
    factory: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    seed(factory)
    original = SqlAlchemyTciFeedbackStore.delete_older_than

    def fail_after_deleting(self: SqlAlchemyTciFeedbackStore, cutoff: datetime) -> int:
        original(self, cutoff)
        raise RuntimeError("the database is gone")

    monkeypatch.setattr(SqlAlchemyTciFeedbackStore, "delete_older_than", fail_after_deleting)
    code, out = run(factory, "--commit", "--operator", OPERATOR)
    assert code == command.EXIT_REFUSED and "nothing deleted" in out
    assert len(left(factory)) == 4


def test_a_reaction_exactly_at_the_limit_is_kept(factory: sessionmaker[Session]) -> None:
    with factory() as session:
        store = SqlAlchemyTciFeedbackStore(session)
        store.put("member-a", "rec-at-limit", FeedbackLabel.USEFUL, ago(RETENTION_DAYS))
        store.put(
            "member-a",
            "rec-just-over",
            FeedbackLabel.USEFUL,
            ago(RETENTION_DAYS) - timedelta(seconds=1),
        )
    assert "1 reactions" in run(factory)[1]
    run(factory, "--commit", "--operator", OPERATOR)
    assert left(factory) == {("member-a", "rec-at-limit")}
