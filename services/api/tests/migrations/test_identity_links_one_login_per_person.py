"""Migration 0013: the database itself refuses a second login for the same person."""

import os
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from sqlalchemy.exc import IntegrityError

API_ROOT = Path(__file__).resolve().parents[2]
BEFORE, AFTER = "20261118_0012", "20261125_0013"
INDEX = "ix_tste_identity_links_person_id"
NOW = datetime(2026, 11, 25, tzinfo=UTC)


class Db:
    def __init__(self, url: str) -> None:
        self.url = url

    def alembic(self, action: str, revision: str) -> None:
        os.environ["DATABASE_URL"] = self.url
        config = Config(str(API_ROOT / "alembic.ini"))
        config.set_main_option("script_location", str(API_ROOT / "migrations"))
        getattr(command, action)(config, revision)

    def engine(self) -> sa.Engine:
        return sa.create_engine(self.url)

    def revision(self) -> str | None:
        with self.engine().connect() as conn:
            return conn.execute(sa.text("select version_num from alembic_version")).scalar()

    def index(self) -> dict[str, Any]:
        indexes = sa.inspect(self.engine()).get_indexes("tste_identity_links")
        (found,) = [i for i in indexes if i["name"] == INDEX]
        return dict(found)

    def link(self, actor: str, person: str) -> None:
        with self.engine().begin() as conn:
            conn.execute(
                sa.text("insert into tste_identity_links values (:a, :p, :t)"),
                {"a": actor, "p": person, "t": NOW},
            )


@pytest.fixture
def db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Db]:
    monkeypatch.setenv("DATABASE_URL", "sqlite://")  # restored afterwards
    yield Db("sqlite:///" + (tmp_path / "migrations.db").as_posix())


def test_the_index_becomes_unique_and_a_second_login_for_a_person_is_refused(db: Db) -> None:
    db.alembic("upgrade", BEFORE)
    assert db.index()["unique"] == 0
    db.alembic("upgrade", AFTER)
    assert db.revision() == AFTER and db.index()["unique"] == 1
    db.link("u-one", "p-a")
    db.link("u-two", "p-b")
    with pytest.raises(IntegrityError):
        db.link("u-three", "p-a")


def test_going_back_lets_two_logins_share_a_person_again(db: Db) -> None:
    db.alembic("upgrade", AFTER)
    db.alembic("downgrade", BEFORE)
    assert db.revision() == BEFORE and db.index()["unique"] == 0
    db.link("u-one", "p-a")
    db.link("u-two", "p-a")


def test_existing_shared_persons_stop_the_upgrade_before_anything_changes(db: Db) -> None:
    db.alembic("upgrade", BEFORE)
    db.link("u-one", "p-a")
    db.link("u-two", "p-a")
    db.link("u-three", "p-b")
    with pytest.raises(RuntimeError, match=r"1 person\(s\).*more than one login"):
        db.alembic("upgrade", AFTER)
    assert db.revision() == BEFORE
    assert db.index()["unique"] == 0  # the old index is still there: nothing was half done
    # revoke the extra link, and the same migration then goes through
    with db.engine().begin() as conn:
        conn.execute(sa.text("delete from tste_identity_links where actor_id = 'u-two'"))
    db.alembic("upgrade", AFTER)
    assert db.revision() == AFTER and db.index()["unique"] == 1


def test_the_model_and_the_migration_agree_on_the_index(db: Db) -> None:
    from app.infrastructure.persistence.models import TsteIdentityLinkRecord

    table = cast(sa.Table, TsteIdentityLinkRecord.__table__)
    (index,) = [i for i in table.indexes if i.name == INDEX]
    assert index.unique is True
    db.alembic("upgrade", AFTER)
    assert db.index()["column_names"] == ["person_id"]
