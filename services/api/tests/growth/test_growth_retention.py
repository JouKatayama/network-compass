"""The retention command deletes growth entries by age only, and only when told to."""

import io
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.commands.growth_retention as command
from app.growth.domain.profile import RETENTION_DAYS, GrowthProfile
from app.infrastructure.database import Base
from app.infrastructure.persistence.growth import SqlAlchemyGrowthProfileStore

NOW = datetime(2026, 12, 15, 9, 0, tzinfo=UTC)
OPERATOR = "ops-hr-1"
SENTINEL = "SENTINEL-RETENTION-TEXT-3317"


def ago(days: float) -> datetime:
    return NOW - timedelta(days=days)


def profile(touched: datetime) -> GrowthProfile:
    return GrowthProfile(
        support_mode=None,
        focus=(SENTINEL,),
        experiences=(),
        chosen_opportunities=(),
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
        store = SqlAlchemyGrowthProfileStore(session)
        store.put("member-a", profile(ago(RETENTION_DAYS + 1)))
        store.put("member-b", profile(ago(RETENTION_DAYS + 90)))
        store.put("member-c", profile(ago(RETENTION_DAYS - 0.01)))
        store.put("member-d", profile(ago(1)))


def run(factory: sessionmaker[Session], *argv: Any) -> tuple[int, str]:
    out = io.StringIO()
    code = command.run(
        ["purge", *[str(a) for a in argv]], session_factory=factory, out=out, clock=lambda: NOW
    )
    return code, out.getvalue()


def remaining(factory: sessionmaker[Session]) -> set[str]:
    with factory() as session:
        store = SqlAlchemyGrowthProfileStore(session)
        return {a for a in ("member-a", "member-b", "member-c", "member-d") if store.get(a)}


def test_the_default_is_the_provisional_year() -> None:
    assert RETENTION_DAYS == 365


def test_a_dry_run_counts_and_deletes_nothing(factory: sessionmaker[Session]) -> None:
    seed(factory)
    code, text = run(factory)
    assert code == 0
    assert "2 profiles" in text and "dry run" in text
    assert remaining(factory) == {"member-a", "member-b", "member-c", "member-d"}


def test_committing_needs_an_operator_and_deletes_only_what_is_older(
    factory: sessionmaker[Session],
) -> None:
    seed(factory)
    code, text = run(factory, "--commit")
    assert code == 1 and "--operator" in text
    assert len(remaining(factory)) == 4
    code, text = run(factory, "--commit", "--operator", OPERATOR)
    assert code == 0 and "deleted: 2 profiles" in text
    assert remaining(factory) == {"member-c", "member-d"}


def test_the_days_can_be_changed_but_not_below_one(factory: sessionmaker[Session]) -> None:
    seed(factory)
    assert run(factory, "--days", 0)[0] == 1
    assert (
        "4 profiles" in run(factory, "--days", 1)[1] or "3 profiles" in run(factory, "--days", 1)[1]
    )
    assert "0 profiles" in run(factory, "--days", 1000)[1]


def test_the_output_is_one_number_and_never_what_was_written(
    factory: sessionmaker[Session],
) -> None:
    seed(factory)
    for args in ((), ("--commit", "--operator", OPERATOR)):
        text = run(factory, *args)[1]
        assert SENTINEL not in text and "member-" not in text


def test_a_profile_touched_exactly_at_the_limit_is_kept(factory: sessionmaker[Session]) -> None:
    with factory() as session:
        store = SqlAlchemyGrowthProfileStore(session)
        store.put("member-a", profile(ago(RETENTION_DAYS)))
        store.put("member-b", profile(ago(RETENTION_DAYS + 1)))
    assert "1 profiles" in run(factory)[1]
    assert run(factory, "--commit", "--operator", OPERATOR)[0] == 0
    with factory() as session:
        store = SqlAlchemyGrowthProfileStore(session)
        assert store.get("member-a") is not None
        assert store.get("member-b") is None
