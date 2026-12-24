"""The offline command that fills the identity links, run against a database and the real API."""

import io
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.commands.tste_identity_links as command
from app.auth.pseudonym import pseudonymize
from app.infrastructure.database import Base
from app.infrastructure.persistence.models import TsteAuditEventRecord, TsteIdentityLinkRecord
from app.infrastructure.persistence.tste_decisions import SqlAlchemyTsteAuditStore
from app.infrastructure.persistence.tste_identity import SqlAlchemyTsteIdentityLinkStore
from app.main import create_app
from app.settings import ApiSettings
from app.tste.domain.governance import Action, TsteRole
from tests.auth.idp import ISSUER, PSEUDONYM_KEY, authenticator
from tests.auth.test_gates import DS, TSTE, tok
from tests.auth.test_gates import settings as gate_settings

NOW = datetime(2026, 11, 25, 9, 0, tzinfo=UTC)
CONFIG = ApiSettings(oidc_issuer=ISSUER, oidc_pseudonym_key=PSEUDONYM_KEY.decode())
OPERATOR = "ops-hr-1"


class Env:
    def __init__(self, tmp: Path, factory: sessionmaker[Session]) -> None:
        self.tmp, self.factory = tmp, factory
        self.counter = 0

    def file(self, text_: str, name: str | None = None) -> Path:
        self.counter += 1
        path = self.tmp / (name or f"links{self.counter}.csv")
        path.write_text(text_, encoding="utf-8")
        return path

    def run(self, *argv: Any, settings: ApiSettings = CONFIG) -> tuple[int, str]:
        out = io.StringIO()
        code = command.run(
            [str(a) for a in argv],
            settings=settings,
            session_factory=self.factory,
            out=out,
            clock=lambda: NOW,
        )
        return code, out.getvalue()

    def rows(self) -> dict[str, str]:
        with self.factory() as session:
            return {
                r.actor_id: r.person_id
                for r in session.scalars(select(TsteIdentityLinkRecord)).all()
            }

    def audit(self) -> list[Any]:
        with self.factory() as session:
            store = SqlAlchemyTsteAuditStore(session)
            return [e for e in store.list_recent(100) if e.action is Action.MANAGE_IDENTITY_LINKS]


@pytest.fixture
def env(tmp_path: Path) -> Iterator[Env]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield Env(tmp_path, sessionmaker(engine, expire_on_commit=False))
    engine.dispose()


def pseudonym(subject: str) -> str:
    return pseudonymize(PSEUDONYM_KEY, ISSUER, subject)


CSV = "subject,person_id\nemployee-1,p-c\nemployee-2,p-a\n"


# ---- dry run and commit ----


def test_a_dry_run_reports_and_writes_nothing(env: Env) -> None:
    code, out = env.run("apply", "--file", env.file(CSV), "--dataset", DS)
    assert code == 0
    assert "2 rows read; add 2, change 0, unchanged 0, problems 0" in out
    assert "dry run" in out and "--commit" in out
    assert env.rows() == {} and env.audit() == []


def test_a_commit_writes_the_links_and_one_audit_event(env: Env) -> None:
    code, out = env.run(
        "apply", "--file", env.file(CSV), "--dataset", DS, "--commit", "--operator", OPERATOR
    )
    assert code == 0 and "applied: added 2" in out
    assert env.rows() == {pseudonym("employee-1"): "p-c", pseudonym("employee-2"): "p-a"}
    (event,) = env.audit()
    assert event.actor_id == OPERATOR and event.actor_role is TsteRole.ADMIN
    assert event.detail == "added-2_changed-0_revoked-0" and event.occurred_at == NOW
    assert event.target_id is None and event.run_id is None


def test_no_real_identifier_reaches_the_output_the_database_or_the_audit(env: Env) -> None:
    text_ = "subject,person_id\nreal.person@corp.example,p-a\nbad subject ,p-b\nx,unknown\n"
    code, out = env.run(
        "apply", "--file", env.file(text_), "--dataset", DS, "--commit", "--operator", OPERATOR
    )
    assert code == 2  # problems: nothing is written
    ok = env.file("subject,person_id\nreal.person@corp.example,p-a\n")
    env.run("apply", "--file", ok, "--dataset", DS, "--commit", "--operator", OPERATOR)
    _, listed = env.run("list")
    with env.factory() as session:
        everything = [
            str(r)
            for t in ("tste_identity_links", "tste_audit_events")
            for r in session.execute(text(f"select * from {t}")).all()
        ]
    haystack = out + listed + " ".join(everything)
    assert "real.person" not in haystack and "corp.example" not in haystack


def test_running_the_same_file_twice_is_harmless(env: Env) -> None:
    path = env.file(CSV)
    args = ("apply", "--file", path, "--dataset", DS, "--commit", "--operator", OPERATOR)
    assert env.run(*args)[0] == 0
    code, out = env.run(*args)
    assert code == 0 and "unchanged 2" in out and "nothing to change" in out
    assert len(env.audit()) == 1  # the second run changed nothing, so it is not an event


def test_nothing_is_written_when_any_row_has_a_problem_even_with_commit(env: Env) -> None:
    text_ = "subject,person_id\nemployee-1,p-c\nemployee-2,p-nobody\n"
    code, out = env.run(
        "apply", "--file", env.file(text_), "--dataset", DS, "--commit", "--operator", OPERATOR
    )
    assert code == 2 and "line 3: unknown_person" in out and "nothing written" in out
    assert env.rows() == {} and env.audit() == []


def test_changing_an_existing_login_to_another_person_needs_allow_change(env: Env) -> None:
    base = ("--dataset", DS, "--commit", "--operator", OPERATOR)
    env.run("apply", "--file", env.file("subject,person_id\nemployee-1,p-c\n"), *base)
    move = env.file("subject,person_id\nemployee-1,p-a\n")
    code, out = env.run("apply", "--file", move, *base)
    assert code == 2 and "change_not_allowed" in out
    assert env.rows() == {pseudonym("employee-1"): "p-c"}
    code, out = env.run("apply", "--file", move, *base, "--allow-change")
    assert code == 0 and "changed 1" in out
    assert env.rows() == {pseudonym("employee-1"): "p-a"}
    # the clock is fixed here, so the two events share a time: compare without relying on order
    assert sorted(e.detail for e in env.audit()) == [
        "added-0_changed-1_revoked-0",
        "added-1_changed-0_revoked-0",
    ]


def test_a_person_can_have_only_one_login(env: Env) -> None:
    base = ("--dataset", DS, "--commit", "--operator", OPERATOR)
    env.run("apply", "--file", env.file("subject,person_id\nemployee-1,p-c\n"), *base)
    code, out = env.run(
        "apply", "--file", env.file("subject,person_id\nemployee-9,p-c\n"), *base, "--allow-change"
    )
    assert code == 2 and "person_already_linked" in out
    assert env.rows() == {pseudonym("employee-1"): "p-c"}


def test_the_database_itself_refuses_a_second_login_even_if_planning_missed_it(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    base = ("--dataset", DS, "--commit", "--operator", OPERATOR)
    env.run("apply", "--file", env.file("subject,person_id\nemployee-1,p-c\n"), *base)
    # As in a race with another run: planning is shown an empty table, the write then collides.
    monkeypatch.setattr(SqlAlchemyTsteIdentityLinkStore, "all_links", lambda self: {})
    code, out = env.run(
        "apply",
        "--file",
        env.file("subject,person_id\nemployee-9,p-c\nemployee-8,p-a\n"),
        *base,
    )
    assert code == 2 and "nothing written: the database refused" in out
    assert env.rows() == {pseudonym("employee-1"): "p-c"}  # not even the valid row went in
    assert len(env.audit()) == 1


def test_a_failure_while_committing_leaves_no_trace(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(self: Any, event: Any) -> None:
        raise RuntimeError("database went away")

    monkeypatch.setattr(SqlAlchemyTsteAuditStore, "append", boom)
    code, out = env.run(
        "apply", "--file", env.file(CSV), "--dataset", DS, "--commit", "--operator", OPERATOR
    )
    assert code == 2 and "nothing written" in out
    assert env.rows() == {}


# ---- revoke and list ----


def test_revoking_by_person_by_file_and_both_with_an_audit_event_each(env: Env) -> None:
    base = ("--commit", "--operator", OPERATOR)
    env.run(
        "apply",
        "--file",
        env.file("subject,person_id\ne1,p-a\ne2,p-b\ne3,p-c\n"),
        "--dataset",
        DS,
        *base,
    )
    code, out = env.run("revoke", "--person-id", "p-a", *base)
    assert code == 0 and "removed 1" in out and set(env.rows().values()) == {"p-b", "p-c"}
    code, out = env.run("revoke", "--file", env.file("subject\ne2\nstranger\n"), *base)
    assert code == 0 and "removed 1, not linked 1" in out and set(env.rows().values()) == {"p-c"}
    assert sorted(e.detail for e in env.audit()) == [
        "added-0_changed-0_revoked-1",
        "added-0_changed-0_revoked-1",
        "added-3_changed-0_revoked-0",
    ]
    assert "stranger" not in out


def test_revoke_dry_run_and_nothing_to_do(env: Env) -> None:
    env.run(
        "apply",
        "--file",
        env.file("subject,person_id\ne1,p-a\n"),
        "--dataset",
        DS,
        "--commit",
        "--operator",
        OPERATOR,
    )
    code, out = env.run("revoke", "--person-id", "p-a")
    assert code == 0 and "dry run" in out and env.rows() != {}
    code, out = env.run("revoke", "--person-id", "p-zzz", "--commit", "--operator", OPERATOR)
    assert code == 0 and "nothing to change" in out


def test_list_shows_people_and_a_short_prefix_never_a_login(env: Env) -> None:
    env.run(
        "apply",
        "--file",
        env.file("subject,person_id\nemployee-1,p-c\n"),
        "--dataset",
        DS,
        "--commit",
        "--operator",
        OPERATOR,
    )
    code, out = env.run("list")
    assert code == 0 and "1 linked" in out and "p-c" in out and "2026-11-25" in out
    assert pseudonym("employee-1") not in out and pseudonym("employee-1")[:8] in out
    assert "employee-1" not in out


# ---- usage errors ----


def test_commit_needs_a_safe_operator_id(env: Env) -> None:
    f = env.file(CSV)
    for extra in ([], ["--operator", "has space"], ["--operator", ""], ["--operator", "x" * 65]):
        code, out = env.run("apply", "--file", f, "--dataset", DS, "--commit", *extra)
        assert code == 1 and "--operator" in out
    assert env.rows() == {}


def test_a_dry_run_also_rejects_a_bad_operator_so_mistakes_show_early(env: Env) -> None:
    code, _ = env.run(
        "apply", "--file", env.file(CSV), "--dataset", DS, "--commit", "--operator", "bad id"
    )
    assert code == 1


def test_an_unknown_dataset_the_apis_settings_and_the_files_are_checked(
    env: Env, tmp_path: Path
) -> None:
    f = env.file(CSV)
    assert env.run("apply", "--file", f, "--dataset", "nope")[0] == 1
    for bad in (
        ApiSettings(),
        ApiSettings(oidc_issuer=ISSUER, oidc_pseudonym_key="short"),
        ApiSettings(oidc_issuer="", oidc_pseudonym_key=PSEUDONYM_KEY.decode()),  # no issuer
    ):
        code, out = env.run("apply", "--file", f, "--dataset", DS, settings=bad)
        assert code == 1 and "PSEUDONYM_KEY" in out
    assert env.run("apply", "--file", tmp_path / "missing.csv", "--dataset", DS)[0] == 1
    binary = tmp_path / "binary.csv"
    binary.write_bytes(b"\xff\xfe\x00bad")
    assert env.run("apply", "--file", binary, "--dataset", DS)[0] == 1
    assert env.run("revoke")[0] == 1


def test_a_utf8_bom_from_a_spreadsheet_is_accepted(env: Env, tmp_path: Path) -> None:
    f = tmp_path / "bom.csv"
    f.write_bytes(b"\xef\xbb\xbfsubject,person_id\nemployee-1,p-c\n")
    code, out = env.run("apply", "--file", f, "--dataset", DS)
    assert code == 0 and "add 1" in out


def test_a_file_inside_the_repository_or_the_application_folder_is_refused(
    env: Env, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = tmp_path / "work"
    (repo / ".git").mkdir(parents=True)
    inside = repo / "links.csv"
    inside.write_text(CSV, encoding="utf-8")
    code, out = env.run("apply", "--file", inside, "--dataset", DS)
    assert code == 1 and "outside the repository" in out

    app_dir = tmp_path / "installed"
    app_dir.mkdir()
    in_app = app_dir / "links.csv"
    in_app.write_text(CSV, encoding="utf-8")
    monkeypatch.setattr(command, "APP_ROOT", app_dir)
    assert env.run("apply", "--file", in_app, "--dataset", DS)[0] == 1
    assert env.run("revoke", "--file", in_app)[0] == 1


def test_a_very_large_file_is_refused(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(command, "MAX_FILE_BYTES", 10)
    assert env.run("apply", "--file", env.file(CSV), "--dataset", DS)[0] == 1


# ---- through the real API ----


def test_a_member_becomes_reachable_after_apply_and_unreachable_after_revoke(env: Env) -> None:
    app = create_app(
        settings=gate_settings(),
        session_factory=env.factory,
        authenticator=authenticator(now=datetime.now(UTC)),
    )
    profile = f"{TSTE}/me/profile"
    with TestClient(app) as client:
        member = tok(["grp-member"], sub="employee-1")

        def ask() -> Any:
            return client.get(profile, params={"datasetId": DS}, headers=member)

        assert (
            ask().status_code == 403 and ask().json()["error"]["code"] == "TSTE_PERSON_NOT_LINKED"
        )
        env.run(
            "apply", "--file", env.file(CSV), "--dataset", DS, "--commit", "--operator", OPERATOR
        )
        assert ask().status_code == 200 and ask().json()["personId"] == "p-c"
        other = client.get(
            profile, params={"datasetId": DS}, headers=tok(["grp-member"], sub="employee-2")
        )
        assert other.json()["personId"] == "p-a"
        env.run("revoke", "--person-id", "p-c", "--commit", "--operator", OPERATOR)
        assert ask().status_code == 403
        assert (
            client.get(
                profile, params={"datasetId": DS}, headers=tok(["grp-member"], sub="employee-2")
            ).status_code
            == 200
        )


def test_the_audit_screen_still_lists_everything_and_shows_the_new_action(env: Env) -> None:
    app = create_app(
        settings=gate_settings(),
        session_factory=env.factory,
        authenticator=authenticator(now=datetime.now(UTC)),
    )
    env.run("apply", "--file", env.file(CSV), "--dataset", DS, "--commit", "--operator", OPERATOR)
    with TestClient(app) as client:
        response = client.get(f"{TSTE}/audit?limit=50", headers=tok(["grp-admin"], sub="adm"))
        assert response.status_code == 200
        events = [e for e in response.json()["events"] if e["action"] == "manage_identity_links"]
        assert len(events) == 1 and events[0]["actorId"] == OPERATOR
        assert "p-c" not in str(events) and pseudonym("employee-1") not in str(events)


def test_no_role_can_manage_the_links_through_the_api() -> None:
    from app.tste.domain.governance import PERMISSIONS

    assert all(Action.MANAGE_IDENTITY_LINKS not in allowed for allowed in PERMISSIONS.values())


def test_the_table_is_empty_to_begin_with(env: Env) -> None:
    with env.factory() as session:
        assert session.scalar(select(func.count()).select_from(TsteAuditEventRecord)) == 0
    assert env.rows() == {}
