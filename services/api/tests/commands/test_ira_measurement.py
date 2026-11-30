"""ADR-019: the measurement's storage, service and offline command, against a real database."""

import io
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.commands.ira_measurement as command
from app.application.effect_measurement import EffectMeasurement, NotConfigured, Registration
from app.domain.effect_measurement import (
    WINDOW_DAYS,
    Arm,
    Cell,
    CellKey,
    Cohort,
    arm_of,
    pseudonym,
)
from app.domain.enums import HireType
from app.infrastructure.database import Base
from app.infrastructure.persistence.ira import SqlAlchemyIraStore
from app.infrastructure.persistence.models import (
    IraCounterRecord,
    IraParticipantRecord,
    IraWindowRecord,
    PersonRecord,
)
from app.settings import ApiSettings

KEY = b"k" * 40
NOW = datetime(2026, 11, 30, 9, 0, tzinfo=UTC)
TODAY = NOW.date()
OPERATOR = "ops-pov-1"


def settings(per_mille: int | None = 500, key: bytes = KEY) -> ApiSettings:
    return ApiSettings(ira_key=key.decode(), ira_holdout_per_mille=per_mille)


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


def add_people(factory: sessionmaker[Session], hire: HireType, count: int) -> list[UUID]:
    ids = [uuid4() for _ in range(count)]
    with factory() as session:
        for number, person in enumerate(ids):
            session.add(
                PersonRecord(
                    id=person,
                    display_name=f"synthetic {number}",
                    joined_at=NOW,
                    hire_type=hire,
                )
            )
        session.commit()
    return ids


class Env:
    def __init__(self, tmp: Path, factory: sessionmaker[Session]) -> None:
        self.tmp, self.factory, self.counter = tmp, factory, 0

    def csv(self, ids: list[Any], header: str = "person_id") -> Path:
        self.counter += 1
        path = self.tmp / f"people{self.counter}.csv"
        path.write_text(header + "\n" + "\n".join(str(i) for i in ids) + "\n", encoding="utf-8")
        return path

    def run(
        self, *argv: Any, config: ApiSettings | None = None, at: datetime = NOW
    ) -> tuple[int, str]:
        out = io.StringIO()
        code = command.run(
            [str(a) for a in argv],
            settings=config or settings(),
            session_factory=self.factory,
            out=out,
            clock=lambda: at,
        )
        return code, out.getvalue()

    def commit(self, name: str, ids: list[Any]) -> tuple[int, str]:
        return self.run(name, "--file", self.csv(ids), "--commit", "--operator", OPERATOR)

    def count(self, record: type) -> int:
        with self.factory() as session:
            return len(session.scalars(select(record)).all())


@pytest.fixture
def env(tmp_path: Path, factory: sessionmaker[Session]) -> Env:
    return Env(tmp_path, factory)


def make(
    factory: sessionmaker[Session], per_mille: int | None = 500
) -> tuple[EffectMeasurement, Session]:
    session = factory()
    measurement = EffectMeasurement(
        SqlAlchemyIraStore(session), key=KEY, holdout_per_mille=per_mille
    )
    return measurement, session


# ---- settings ----


def test_the_key_and_the_holdout_share_are_checked_when_the_settings_are_made() -> None:
    with pytest.raises(ValueError, match="at least 32"):
        ApiSettings(ira_key="short")
    with pytest.raises(ValueError, match="between 0 and 1000"):
        ApiSettings(ira_holdout_per_mille=1001)
    with pytest.raises(ValueError, match="between 0 and 1000"):
        ApiSettings(ira_holdout_per_mille=-1)
    assert ApiSettings().ira_holdout_per_mille is None
    assert "kkkk" not in repr(settings())


def test_the_environment_is_read_and_a_bad_share_stops_the_start(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("NETWORK_COMPASS_IRA_KEY", "k" * 40)
    monkeypatch.setenv("NETWORK_COMPASS_IRA_HOLDOUT_PER_MILLE", "250")
    loaded = ApiSettings.from_environment()
    assert (loaded.ira_key, loaded.ira_holdout_per_mille) == ("k" * 40, 250)
    monkeypatch.setenv("NETWORK_COMPASS_IRA_HOLDOUT_PER_MILLE", "ten")
    with pytest.raises(ValueError, match="integer"):
        ApiSettings.from_environment()
    monkeypatch.setenv("NETWORK_COMPASS_IRA_HOLDOUT_PER_MILLE", "")
    assert ApiSettings.from_environment().ira_holdout_per_mille is None


# ---- storage ----


def test_the_tables_hold_no_person_id_and_no_name(factory: sessionmaker[Session]) -> None:
    columns = {
        table: {c["name"] for c in inspect(factory().get_bind()).get_columns(table)}
        for table in ("ira_participants", "ira_windows", "ira_counters")
    }
    assert columns == {
        "ira_participants": {"pseudonym", "cohort", "registered_at"},
        "ira_windows": {"pseudonym", "arm", "cohort", "opened_on", "recommended", "contacted"},
        "ira_counters": {"arm", "cohort", "period", "persons", "contacted"},
    }


def test_a_registered_person_is_stored_only_as_a_pseudonym(
    env: Env, factory: sessionmaker[Session]
) -> None:
    (person,) = add_people(factory, HireType.GRADUATE, 1)
    assert env.commit("register", [person])[0] == command.EXIT_OK
    with factory() as session:
        (row,) = session.scalars(select(IraParticipantRecord)).all()
    assert row.pseudonym == pseudonym(KEY, person)
    assert row.cohort == "GRADUATE"
    assert str(person) not in (row.pseudonym, row.cohort)


def test_the_store_never_commits_by_itself(factory: sessionmaker[Session]) -> None:
    session = factory()
    store = SqlAlchemyIraStore(session)
    store.add_participant("a" * 32, Cohort.GRADUATE, NOW)
    store.put_counters({CellKey(Arm.HOLDOUT, Cohort.GRADUATE, "2026-11"): Cell(1, 0)})
    session.rollback()
    assert store.participants_by_cohort() == {} and store.counters() == {}


# ---- service ----


def test_only_experienced_hires_and_graduates_can_take_part(
    factory: sessionmaker[Session],
) -> None:
    measurement, _ = make(factory)
    assert measurement.register(uuid4(), HireType.OTHER, NOW) is Registration.NOT_ELIGIBLE
    person = uuid4()
    assert measurement.register(person, HireType.EXPERIENCED, NOW) is Registration.REGISTERED
    assert measurement.register(person, HireType.EXPERIENCED, NOW) is Registration.ALREADY
    assert measurement.is_registered(person)
    assert measurement.check_registration(person, HireType.EXPERIENCED) is Registration.ALREADY


def test_a_window_cannot_open_until_the_holdout_share_is_set(
    factory: sessionmaker[Session],
) -> None:
    person = uuid4()
    measurement, _ = make(factory, per_mille=None)
    measurement.register(person, HireType.GRADUATE, NOW)
    with pytest.raises(NotConfigured):
        measurement.open_window(person, TODAY)


def test_a_window_opens_only_for_a_participant_and_in_the_arm_the_key_decides(
    factory: sessionmaker[Session],
) -> None:
    measurement, _ = make(factory)
    person, stranger = uuid4(), uuid4()
    measurement.register(person, HireType.GRADUATE, NOW)
    assert measurement.open_window(stranger, TODAY) is None
    window = measurement.open_window(person, TODAY)
    assert window is not None
    assert window.arm is arm_of(KEY, person, holdout_per_mille=500)
    assert window.person == pseudonym(KEY, person)
    assert measurement.open_window(person, TODAY + timedelta(days=3)) == window


def test_an_open_window_keeps_its_arm_when_the_holdout_share_changes_later(
    factory: sessionmaker[Session],
) -> None:
    people = [uuid4() for _ in range(60)]
    store = SqlAlchemyIraStore(factory())
    first = EffectMeasurement(store, key=KEY, holdout_per_mille=500)
    later = EffectMeasurement(store, key=KEY, holdout_per_mille=0)
    for person in people:
        first.register(person, HireType.GRADUATE, NOW)
    opened = {person: first.open_window(person, TODAY) for person in people}
    assert {w.arm for w in opened.values() if w} == {Arm.RECOMMENDED, Arm.HOLDOUT}
    assert all(later.open_window(p, TODAY) == opened[p] for p in people)


def test_only_the_recommended_arm_is_shown_recommendations_and_only_inside_the_window(
    factory: sessionmaker[Session],
) -> None:
    everyone, _ = make(factory, per_mille=0)
    person = uuid4()
    everyone.register(person, HireType.GRADUATE, NOW)
    assert everyone.record_recommendation(person, TODAY) is False  # no window yet
    everyone.open_window(person, TODAY)
    assert everyone.record_recommendation(person, TODAY) is True
    after = TODAY + timedelta(days=WINDOW_DAYS)
    assert everyone.record_recommendation(person, after) is False
    assert everyone.record_contact(person, after) is False

    nobody, _ = make(factory, per_mille=1000)
    other = uuid4()
    nobody.register(other, HireType.GRADUATE, NOW)
    nobody.open_window(other, TODAY)
    with pytest.raises(ValueError, match="holdout"):
        nobody.record_recommendation(other, TODAY)


def test_closing_folds_a_window_into_the_counters_and_removes_the_person_record(
    factory: sessionmaker[Session],
) -> None:
    measurement, session = make(factory, per_mille=0)
    people = [uuid4() for _ in range(3)]
    for person in people:
        measurement.register(person, HireType.GRADUATE, NOW)
        measurement.open_window(person, TODAY)
        measurement.record_recommendation(person, TODAY)
    measurement.record_contact(people[0], TODAY)
    assert measurement.close_due(TODAY + timedelta(days=WINDOW_DAYS - 1)) == 0
    assert measurement.close_due(TODAY + timedelta(days=WINDOW_DAYS)) == 3
    store = SqlAlchemyIraStore(session)
    assert store.count_windows() == 0
    assert store.counters() == {CellKey(Arm.RECOMMENDED, Cohort.GRADUATE, "2026-11"): Cell(3, 1)}
    assert measurement.close_due(TODAY + timedelta(days=99)) == 0


def test_a_recommended_person_who_was_never_shown_anything_is_not_counted(
    factory: sessionmaker[Session],
) -> None:
    measurement, session = make(factory, per_mille=0)
    person = uuid4()
    measurement.register(person, HireType.GRADUATE, NOW)
    measurement.open_window(person, TODAY)
    assert measurement.close_due(TODAY + timedelta(days=WINDOW_DAYS)) == 1
    assert SqlAlchemyIraStore(session).counters() == {}


def test_windows_closed_on_different_days_add_up_in_the_same_month(
    factory: sessionmaker[Session],
) -> None:
    measurement, session = make(factory, per_mille=0)
    early, late = uuid4(), uuid4()
    for person, opened in ((early, TODAY - timedelta(days=2)), (late, TODAY)):
        measurement.register(person, HireType.EXPERIENCED, NOW)
        measurement.open_window(person, opened)
        measurement.record_recommendation(person, opened)
    measurement.record_contact(late, TODAY)
    assert measurement.close_due(TODAY + timedelta(days=WINDOW_DAYS - 2)) == 1
    assert measurement.close_due(TODAY + timedelta(days=WINDOW_DAYS)) == 1
    assert SqlAlchemyIraStore(session).counters() == {
        CellKey(Arm.RECOMMENDED, Cohort.EXPERIENCED, "2026-11"): Cell(2, 1)
    }


def test_the_service_refuses_a_key_that_is_too_short(factory: sessionmaker[Session]) -> None:
    with pytest.raises(ValueError, match="at least 32"):
        EffectMeasurement(SqlAlchemyIraStore(factory()), key=b"short", holdout_per_mille=0)


# ---- the command: register and revoke ----


def test_a_dry_run_reads_and_writes_nothing(env: Env, factory: sessionmaker[Session]) -> None:
    people = add_people(factory, HireType.GRADUATE, 2)
    code, out = env.run("register", "--file", env.csv(people))
    assert code == command.EXIT_OK
    assert "dry run" in out and "add 2" in out and "nothing written" in out
    assert env.count(IraParticipantRecord) == 0


def test_a_commit_needs_an_operator_of_the_right_form(
    env: Env, factory: sessionmaker[Session]
) -> None:
    people = add_people(factory, HireType.GRADUATE, 1)
    path = env.csv(people)
    for operator in ("", "has space", "x" * 65):
        code, out = env.run("register", "--file", path, "--commit", "--operator", operator)
        assert (code, "operator" in out) == (command.EXIT_USAGE, True)
    code, _ = env.run("register", "--file", path, "--commit")
    assert code == command.EXIT_USAGE
    assert env.count(IraParticipantRecord) == 0


def test_register_adds_each_person_once_and_a_second_run_changes_nothing(
    env: Env, factory: sessionmaker[Session]
) -> None:
    people = add_people(factory, HireType.EXPERIENCED, 3)
    code, out = env.commit("register", [*people, people[0]])
    assert code == command.EXIT_OK and "added 3" in out
    assert env.count(IraParticipantRecord) == 3
    code, out = env.commit("register", people)
    assert code == command.EXIT_OK and "nothing to change" in out


def test_one_bad_row_stops_the_whole_file_and_never_quotes_the_value(
    env: Env, factory: sessionmaker[Session]
) -> None:
    people = add_people(factory, HireType.GRADUATE, 2)
    secret = "not-a-uuid-secret"
    code, out = env.commit("register", [people[0], secret, people[1]])
    assert code == command.EXIT_REFUSED
    assert "line 3: bad_person_id" in out and secret not in out
    assert env.count(IraParticipantRecord) == 0


def test_an_unknown_person_and_a_person_outside_the_cohorts_stop_the_file(
    env: Env, factory: sessionmaker[Session]
) -> None:
    (graduate,) = add_people(factory, HireType.GRADUATE, 1)
    (other,) = add_people(factory, HireType.OTHER, 1)
    code, out = env.commit("register", [graduate, uuid4()])
    assert code == command.EXIT_REFUSED and "line 3: unknown_person" in out
    code, out = env.commit("register", [graduate, other])
    assert code == command.EXIT_REFUSED and "line 3: not_eligible" in out
    assert env.count(IraParticipantRecord) == 0


def test_the_header_must_be_person_id_alone(env: Env, factory: sessionmaker[Session]) -> None:
    people = add_people(factory, HireType.GRADUATE, 1)
    path = env.csv(people, header="person_id,name")
    code, out = env.run("register", "--file", path, "--commit", "--operator", OPERATOR)
    assert code == command.EXIT_REFUSED and "bad_header" in out


def test_the_input_file_must_be_outside_the_repository() -> None:
    with pytest.raises(command.UsageError, match="outside the repository"):
        command._read(command.APP_ROOT / "people.csv")


def open_a_counted_window(factory: sessionmaker[Session], person: UUID, day: date) -> None:
    measurement, session = make(factory, per_mille=0)
    measurement.open_window(person, day)
    measurement.record_recommendation(person, day)
    measurement.record_contact(person, day)
    session.commit()


def test_revoke_removes_the_participant_and_drops_an_open_window_uncounted(
    env: Env, factory: sessionmaker[Session]
) -> None:
    people = add_people(factory, HireType.GRADUATE, 2)
    env.commit("register", people)
    open_a_counted_window(factory, people[0], TODAY)
    assert env.count(IraWindowRecord) == 1
    code, out = env.commit("revoke", [people[0], uuid4()])
    assert code == command.EXIT_OK and "removed 1, not registered 1" in out
    assert env.count(IraParticipantRecord) == 1 and env.count(IraWindowRecord) == 0
    env.run("close", "--commit", "--operator", OPERATOR, at=NOW + timedelta(days=60))
    assert env.count(IraCounterRecord) == 0


def test_a_revoke_dry_run_changes_nothing(env: Env, factory: sessionmaker[Session]) -> None:
    people = add_people(factory, HireType.GRADUATE, 1)
    env.commit("register", people)
    code, out = env.run("revoke", "--file", env.csv(people))
    assert code == command.EXIT_OK and "remove 1" in out and "dry run" in out
    assert env.count(IraParticipantRecord) == 1


# ---- the command: status, close, report ----


def test_status_shows_counts_only(env: Env, factory: sessionmaker[Session]) -> None:
    graduates = add_people(factory, HireType.GRADUATE, 2)
    experienced = add_people(factory, HireType.EXPERIENCED, 1)
    env.commit("register", [*graduates, *experienced])
    code, out = env.run("status")
    assert code == command.EXIT_OK
    assert "GRADUATE: 2" in out and "EXPERIENCED: 1" in out
    assert "holdout share: 500 per mille" in out
    assert not any(str(p) in out or pseudonym(KEY, p) in out for p in [*graduates, *experienced])
    assert "not set" in env.run("status", config=settings(per_mille=None))[1]


def test_close_is_a_dry_run_unless_committed(env: Env, factory: sessionmaker[Session]) -> None:
    people = add_people(factory, HireType.GRADUATE, 2)
    env.commit("register", people)
    for person in people:
        open_a_counted_window(factory, person, TODAY)
    later = NOW + timedelta(days=WINDOW_DAYS)
    code, out = env.run("close", at=later)
    assert code == command.EXIT_OK and "2 windows are past" in out and "dry run" in out
    assert env.count(IraWindowRecord) == 2
    code, out = env.run("close", "--commit", "--operator", OPERATOR, at=later)
    assert code == command.EXIT_OK and "closed: 2" in out
    assert (env.count(IraWindowRecord), env.count(IraCounterRecord)) == (0, 1)


def put_counters(factory: sessionmaker[Session], cells: dict[CellKey, Cell]) -> None:
    with factory() as session:
        SqlAlchemyIraStore(session).put_counters(cells)
        session.commit()


def test_report_adds_the_months_then_hides_small_cells_and_gives_no_totals(
    env: Env, factory: sessionmaker[Session]
) -> None:
    put_counters(
        factory,
        {
            CellKey(Arm.RECOMMENDED, Cohort.GRADUATE, "2026-10"): Cell(6, 2),
            CellKey(Arm.RECOMMENDED, Cohort.GRADUATE, "2026-11"): Cell(30, 12),
            CellKey(Arm.HOLDOUT, Cohort.GRADUATE, "2026-11"): Cell(4, 1),
        },
    )
    code, out = env.run("report")
    assert code == command.EXIT_OK
    rows = [line.split() for line in out.splitlines() if line.startswith("  all")]
    assert rows == [
        ["all", "GRADUATE", "holdout", "persons", "(非表示)", "contacted", "(非表示)"],
        ["all", "GRADUATE", "recommended", "persons", "36", "contacted", "14"],
    ]
    assert "difference" not in out
    assert "参考値" in out and "合計は出さず" in out


def test_the_report_has_no_option_to_lower_the_small_cell_limit(
    env: Env,
) -> None:
    with pytest.raises(SystemExit):
        env.run("report", "--min-cell", "1")


def test_a_difference_is_given_only_when_both_arms_are_visible(
    env: Env, factory: sessionmaker[Session]
) -> None:
    put_counters(
        factory,
        {
            CellKey(Arm.RECOMMENDED, Cohort.GRADUATE, "2026-11"): Cell(40, 20),
            CellKey(Arm.HOLDOUT, Cohort.GRADUATE, "2026-11"): Cell(40, 10),
        },
    )
    out = env.run("report")[1]
    assert "difference all GRADUATE: +25.0 points" in out


def test_report_by_month_shows_each_month_apart(env: Env, factory: sessionmaker[Session]) -> None:
    put_counters(
        factory,
        {
            CellKey(Arm.RECOMMENDED, Cohort.GRADUATE, "2026-10"): Cell(6, 2),
            CellKey(Arm.RECOMMENDED, Cohort.GRADUATE, "2026-11"): Cell(30, 12),
        },
    )
    whole = env.run("report")[1]
    by_month = env.run("report", "--by-month")[1]
    assert "2026-10" not in whole and "2026-11" not in whole
    assert "2026-10" in by_month and "2026-11" in by_month


def test_an_empty_report_says_so(env: Env) -> None:
    assert "no closed windows yet" in env.run("report")[1]


def test_every_subcommand_needs_the_key(env: Env) -> None:
    for argv in (["status"], ["report"], ["close"]):
        code, out = env.run(*argv, config=ApiSettings())
        assert code == command.EXIT_USAGE and "NETWORK_COMPASS_IRA_KEY" in out


def test_a_failure_while_closing_leaves_the_windows_and_the_counters_as_they_were(
    env: Env, factory: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    people = add_people(factory, HireType.GRADUATE, 2)
    env.commit("register", people)
    for person in people:
        open_a_counted_window(factory, person, TODAY)

    def refuse(self: SqlAlchemyIraStore, pseudonyms: list[str]) -> None:
        raise RuntimeError("the database is gone")

    monkeypatch.setattr(SqlAlchemyIraStore, "delete_windows", refuse)
    later = NOW + timedelta(days=WINDOW_DAYS)
    code, out = env.run("close", "--commit", "--operator", OPERATOR, at=later)
    assert code == command.EXIT_REFUSED and "nothing written" in out
    assert (env.count(IraWindowRecord), env.count(IraCounterRecord)) == (2, 0)


# ---- the command: purge (end of the PoV) ----


def seeded_pov(env: Env, factory: sessionmaker[Session]) -> None:
    people = add_people(factory, HireType.GRADUATE, 3)
    env.commit("register", people)
    open_a_counted_window(factory, people[0], TODAY)
    put_counters(factory, {CellKey(Arm.RECOMMENDED, Cohort.GRADUATE, "2026-10"): Cell(12, 5)})


def test_a_purge_dry_run_says_what_would_go_and_removes_nothing(
    env: Env, factory: sessionmaker[Session]
) -> None:
    seeded_pov(env, factory)
    code, out = env.run("purge")
    assert code == command.EXIT_OK and "dry run" in out
    assert "participants 3" in out and "open windows 1" in out and "counters 0 (kept)" in out
    assert (env.count(IraParticipantRecord), env.count(IraWindowRecord)) == (3, 1)


def test_a_purge_removes_participants_and_windows_and_keeps_the_result(
    env: Env, factory: sessionmaker[Session]
) -> None:
    seeded_pov(env, factory)
    code, out = env.run("purge", "--commit", "--operator", OPERATOR)
    assert code == command.EXIT_OK and "purged: participants 3, windows 1, counters 0" in out
    assert (env.count(IraParticipantRecord), env.count(IraWindowRecord)) == (0, 0)
    assert env.count(IraCounterRecord) == 1
    later = NOW + timedelta(days=60)
    assert "nothing to change" in env.run("purge", "--commit", "--operator", OPERATOR, at=later)[1]


def test_the_counters_go_only_when_asked_to(env: Env, factory: sessionmaker[Session]) -> None:
    seeded_pov(env, factory)
    code, out = env.run("purge", "--include-counters", "--commit", "--operator", OPERATOR)
    assert code == command.EXIT_OK and "counters 1" in out
    assert [
        env.count(IraParticipantRecord),
        env.count(IraWindowRecord),
        env.count(IraCounterRecord),
    ] == [0, 0, 0]


def test_a_purge_needs_an_operator_and_leaves_everything_without_one(
    env: Env, factory: sessionmaker[Session]
) -> None:
    seeded_pov(env, factory)
    assert env.run("purge", "--commit")[0] == command.EXIT_USAGE
    assert env.run("purge", "--include-counters", "--commit", "--operator", "a b")[0] == (
        command.EXIT_USAGE
    )
    assert (env.count(IraParticipantRecord), env.count(IraCounterRecord)) == (3, 1)


def test_a_purge_that_fails_leaves_everything_as_it_was(
    env: Env, factory: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    seeded_pov(env, factory)
    original = SqlAlchemyIraStore.clear

    def half_then_fail(self: SqlAlchemyIraStore, *, counters: bool) -> None:
        original(self, counters=counters)
        raise RuntimeError("the database is gone")

    monkeypatch.setattr(SqlAlchemyIraStore, "clear", half_then_fail)
    code, out = env.run("purge", "--include-counters", "--commit", "--operator", OPERATOR)
    assert code == command.EXIT_REFUSED and "nothing written" in out
    assert (env.count(IraParticipantRecord), env.count(IraWindowRecord)) == (3, 1)
    assert env.count(IraCounterRecord) == 1
