"""A database built by the migrations has the same tables and columns as the models describe.

Local development builds tables from the models, so a table or column that has no migration works
there and fails in a database that was migrated. This test builds one by migration and compares.
"""

from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext

from app.infrastructure.database import Base
from app.infrastructure.persistence import models  # noqa: F401  (registers every table)

API_ROOT = Path(__file__).resolve().parents[2]


def config_for(url: str, monkeypatch: pytest.MonkeyPatch) -> Config:
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(API_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(API_ROOT / "migrations"))
    return config


def missing_tables_and_columns(engine: sa.Engine) -> list[str]:
    with engine.connect() as conn:
        diffs = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    found: list[str] = []
    for diff in diffs:
        for item in diff if isinstance(diff, list) else [diff]:
            kind = item[0]
            if kind == "add_table":
                found.append(f"table {item[1].name} has no migration")
            elif kind == "add_column":
                found.append(f"column {item[2]}.{item[3].name} has no migration")
            elif kind == "remove_table":
                found.append(f"table {item[1].name} is migrated but not in the models")
            elif kind == "remove_column":
                found.append(f"column {item[2]}.{item[3].name} is migrated but not in the models")
    return found


def test_a_migrated_database_has_every_table_and_column_the_models_have(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    url = "sqlite:///" + (tmp_path / "migrated.db").as_posix()
    command.upgrade(config_for(url, monkeypatch), "head")
    assert missing_tables_and_columns(sa.create_engine(url)) == []


def _checks(engine: sa.Engine) -> dict[tuple[str, str], str]:
    inspector = sa.inspect(engine)
    return {
        (table, str(ck["name"])): " ".join(str(ck["sqltext"]).split())
        for table in inspector.get_table_names()
        if table != "alembic_version"
        for ck in inspector.get_check_constraints(table)
    }


def test_a_migrated_database_has_the_same_check_constraints_as_the_models(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # compare_metadata does not look at CHECK constraints, so an enum value added to a model but
    # not to its migration (MENTORING_SESSION until 0023) slipped through. Compare them directly.
    migrated = "sqlite:///" + (tmp_path / "migrated.db").as_posix()
    command.upgrade(config_for(migrated, monkeypatch), "head")
    built = sa.create_engine("sqlite:///" + (tmp_path / "built.db").as_posix())
    Base.metadata.create_all(built)
    expected = _checks(built)
    actual = _checks(sa.create_engine(migrated))
    assert {k: v for k, v in actual.items() if k in expected} == expected


def test_0023_adds_mentoring_session_to_the_type_check_and_can_be_undone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    url = "sqlite:///" + (tmp_path / "mentoring.db").as_posix()
    config = config_for(url, monkeypatch)
    command.upgrade(config, "20261205_0022")
    engine = sa.create_engine(url)
    before = _checks(engine)[("interaction_events", "ck_interaction_events_interaction_type")]
    assert "MENTORING_SESSION" not in before
    command.upgrade(config, "head")
    after = _checks(engine)[("interaction_events", "ck_interaction_events_interaction_type")]
    assert "MENTORING_SESSION" in after
    command.downgrade(config, "20261205_0022")
    assert _checks(engine)[("interaction_events", "ck_interaction_events_interaction_type")] == (
        before
    )


def test_0024_starts_old_requests_at_revision_1_and_keeps_stored_cycles(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    url = "sqlite:///" + (tmp_path / "cycles.db").as_posix()
    config = config_for(url, monkeypatch)
    command.upgrade(config, "20261228_0023")
    engine = sa.create_engine(url)
    with engine.begin() as conn:
        conn.execute(
            sa.text(
                "INSERT INTO tste_support_requests (request_id, dataset_id, updated_at, payload)"
                " VALUES ('R1', 'demo-five', '2027-01-18 00:00:00', '{}')"
            )
        )
    command.upgrade(config, "head")
    with engine.begin() as conn:
        assert conn.execute(sa.text("SELECT revision FROM tste_support_requests")).scalar() == 1
        conn.execute(
            sa.text(
                "INSERT INTO tste_review_cycles"
                " (record_key, dataset_id, cycle_id, version, created_at, payload)"
                " VALUES ('k', 'demo-five', 'C1', 1, '2027-01-18 00:00:00', '{}')"
            )
        )
    # Going back would lose a stored cycle without a trace, so it is refused.
    with pytest.raises(RuntimeError, match="tste_review_cycles has rows"):
        command.downgrade(config, "20261228_0023")
    with engine.begin() as conn:
        conn.execute(sa.text("DELETE FROM tste_review_cycles"))
    command.downgrade(config, "20261228_0023")
    assert "tste_review_cycles" not in sa.inspect(engine).get_table_names()
    columns = {c["name"] for c in sa.inspect(engine).get_columns("tste_support_requests")}
    assert "revision" not in columns


def test_0017_keeps_existing_skills_private_and_can_be_undone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    url = "sqlite:///" + (tmp_path / "step.db").as_posix()
    config = config_for(url, monkeypatch)
    command.upgrade(config, "20261129_0016")
    engine = sa.create_engine(url)
    with engine.begin() as conn:
        conn.execute(sa.text("PRAGMA foreign_keys=OFF"))
        conn.execute(
            sa.text(
                "insert into person_skills (person_id, skill_id, declared_at) values (:p, :s, :t)"
            ),
            {
                "p": "00000000000000000000000000000001",
                "s": "00000000000000000000000000000002",
                "t": "2026-11-29",
            },
        )
    command.upgrade(config, "head")
    with engine.connect() as conn:
        assert conn.execute(sa.text("select is_public from person_skills")).scalar() in (0, False)
    command.downgrade(config, "20261129_0016")
    inspector = sa.inspect(sa.create_engine(url))
    assert "profile_views" not in inspector.get_table_names()
    assert "is_public" not in [c["name"] for c in inspector.get_columns("person_skills")]


def test_0018_drops_views_recorded_before_anyone_agreed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    url = "sqlite:///" + (tmp_path / "views.db").as_posix()
    config = config_for(url, monkeypatch)
    command.upgrade(config, "20261201_0017")
    engine = sa.create_engine(url)
    with engine.begin() as conn:
        conn.execute(
            sa.text(
                "insert into profile_views (viewer_id, viewed_person_id, viewed_at) "
                "values (:a, :b, '2026-11-30')"
            ),
            {"a": "00000000000000000000000000000001", "b": "00000000000000000000000000000002"},
        )
    command.upgrade(config, "head")
    with engine.connect() as conn:
        assert conn.execute(sa.text("select count(*) from profile_views")).scalar() == 0
        assert conn.execute(sa.text("select count(*) from profile_view_consents")).scalar() == 0
    command.downgrade(config, "20261201_0017")
    assert "profile_view_consents" not in sa.inspect(sa.create_engine(url)).get_table_names()
