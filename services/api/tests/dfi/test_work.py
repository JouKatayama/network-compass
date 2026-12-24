"""Work that can continue while a judgment is pending (AT-DFI-12/13/14)."""

import pytest

from app.dfi.domain.enums import JudgmentStatus as S
from app.dfi.domain.fixtures import SYNTHETIC_TASKS_V1
from app.dfi.domain.governance import DfiRole
from app.dfi.domain.request import JudgmentRequest
from app.dfi.domain.work import BLOCKED, Continuation, Task, WorkKind, classify_task
from tests.dfi.fakes import World, new_judgment
from tests.dfi.support import draft, pending

R = DfiRole
C = Continuation


def task(kind: WorkKind | None) -> Task:
    return Task(
        task_id="task-02", project_ref="project-demo-a", title="作業（合成）", work_kind=kind
    )


def request_for(
    task_ref: str | None, status: S = S.PENDING_REVIEW, project: str = "project-demo-a"
) -> JudgmentRequest:
    base = pending()
    return base.model_copy(update={"task_ref": task_ref, "status": status, "project_ref": project})


# ---- the pure rule ----


def test_a_task_nobody_classified_is_blocked_whatever_else_is_true() -> None:
    assert classify_task(task(None), ()) is C.UNKNOWN_DEPENDENCY
    assert classify_task(task(None), (request_for("task-02"),)) is C.UNKNOWN_DEPENDENCY
    assert C.UNKNOWN_DEPENDENCY in BLOCKED


def test_preparation_is_safe_only_while_a_judgment_is_pending_on_it() -> None:
    assert (
        classify_task(task(WorkKind.PREPARATION), (request_for("task-02"),)) is C.SAFE_PREPARATION
    )
    assert classify_task(task(WorkKind.PREPARATION), ()) is C.NO_PENDING_JUDGMENT


def test_work_that_depends_on_a_judgment_is_never_safe_while_it_is_open() -> None:
    assert (
        classify_task(task(WorkKind.DEPENDENT), (request_for("task-02"),)) is C.WAITS_FOR_JUDGMENT
    )
    assert C.WAITS_FOR_JUDGMENT in BLOCKED
    assert C.SAFE_PREPARATION not in BLOCKED


@pytest.mark.parametrize("status", [S.PENDING_REVIEW, S.NEEDS_INFORMATION, S.ESCALATION_REQUESTED])
def test_every_open_status_counts_as_pending(status: S) -> None:
    got = classify_task(task(WorkKind.DEPENDENT), (request_for("task-02", status),))
    assert got is C.WAITS_FOR_JUDGMENT


@pytest.mark.parametrize(
    "status",
    [S.DRAFT, S.AGREED_ON_RECORD, S.DECLINED_ON_RECORD, S.WITHDRAWN, S.CANCELLED],
)
def test_a_judgment_that_is_not_open_does_not_block(status: S) -> None:
    got = classify_task(task(WorkKind.DEPENDENT), (request_for("task-02", status),))
    assert got is C.NO_PENDING_JUDGMENT


def test_a_judgment_about_another_task_or_project_does_not_block() -> None:
    other_task = request_for("task-09")
    other_project = request_for("task-02", project="project-demo-b")
    assert classify_task(task(WorkKind.DEPENDENT), (other_task, other_project)) is (
        C.NO_PENDING_JUDGMENT
    )
    assert classify_task(task(WorkKind.DEPENDENT), (request_for(None),)) is C.NO_PENDING_JUDGMENT


def test_the_same_inputs_give_the_same_answer() -> None:
    reqs = (request_for("task-02"),)
    assert {classify_task(task(WorkKind.DEPENDENT), reqs) for _ in range(20)} == {
        C.WAITS_FOR_JUDGMENT
    }


def test_a_draft_helper_is_not_pending() -> None:
    assert draft().status is S.DRAFT


# ---- through the service ----


def states(
    world: World, role: DfiRole = R.MEMBER, who: str = "m-requester"
) -> dict[str, Continuation]:
    return {v.task.task_id: v.continuation for v in world.service(role, who).tasks()}


def ask_about(
    world: World, task_ref: str, role: DfiRole = R.MEMBER, who: str = "m-requester"
) -> str:
    svc = world.service(role, who)
    created = svc.create(new_judgment(task_ref=task_ref))
    svc.submit(created.request.request_id)
    return created.request.request_id


def test_the_fixture_has_all_three_kinds_including_one_nobody_classified() -> None:
    kinds = {t.task_id: t.work_kind for t in SYNTHETIC_TASKS_V1}
    assert kinds == {
        "task-01": WorkKind.PREPARATION,
        "task-02": WorkKind.DEPENDENT,
        "task-03": None,
    }


def test_with_nothing_pending_only_the_unclassified_task_is_blocked() -> None:
    world = World()
    assert states(world) == {
        "task-01": C.NO_PENDING_JUDGMENT,
        "task-02": C.NO_PENDING_JUDGMENT,
        "task-03": C.UNKNOWN_DEPENDENCY,
    }


def test_a_pending_judgment_blocks_the_dependent_task_and_leaves_preparation_safe() -> None:
    world = World()
    ask_about(world, "task-02")
    ask_about(world, "task-01")
    got = states(world)
    assert got["task-02"] is C.WAITS_FOR_JUDGMENT
    assert got["task-01"] is C.SAFE_PREPARATION
    assert got["task-03"] is C.UNKNOWN_DEPENDENCY
    blocked = {v.task.task_id for v in world.service(R.MEMBER, "m-requester").tasks() if v.blocked}
    assert blocked == {"task-02", "task-03"}


def test_a_recorded_outcome_releases_the_task() -> None:
    world = World()
    request_id = ask_about(world, "task-02")
    assert states(world)["task-02"] is C.WAITS_FOR_JUDGMENT
    world.service(R.PL, "m-pl").record_agreement(request_id, 1)
    assert states(world)["task-02"] is C.NO_PENDING_JUDGMENT


def test_waiting_changes_nothing_and_never_makes_a_task_safe() -> None:
    world = World()
    ask_about(world, "task-02")
    world.pass_deadline()
    assert states(world)["task-02"] is C.WAITS_FOR_JUDGMENT
    assert states(world)["task-03"] is C.UNKNOWN_DEPENDENCY


def test_the_request_id_is_shown_only_to_someone_who_may_see_that_request() -> None:
    world = World()
    request_id = ask_about(world, "task-02")

    def ids(role: DfiRole, who: str) -> dict[str, str | None]:
        return {v.task.task_id: v.pending_request_id for v in world.service(role, who).tasks()}

    assert ids(R.MEMBER, "m-requester")["task-02"] == request_id
    assert ids(R.PL, "m-pl")["task-02"] == request_id
    stranger = ids(R.MEMBER, "m-other")
    assert stranger["task-02"] is None
    assert states(world, R.MEMBER, "m-other")["task-02"] is C.WAITS_FOR_JUDGMENT


def test_the_state_does_not_depend_on_who_is_looking() -> None:
    world = World()
    ask_about(world, "task-02")
    ask_about(world, "task-01")
    seen = [states(world, r, f"x-{r.value}") for r in (R.MEMBER, R.PL, R.PEER_REVIEWER, R.SPONSOR)]
    assert all(s == seen[0] for s in seen)


def test_a_project_filter_narrows_the_list_and_an_unknown_project_is_empty() -> None:
    world = World()
    svc = world.service(R.PL, "m-pl")
    assert len(svc.tasks("project-demo-a")) == 3
    assert svc.tasks("project-unknown") == ()


def test_administrators_cannot_read_tasks_and_the_attempt_is_audited() -> None:
    from app.dfi.application.access import AccessDeniedError

    world = World()
    with pytest.raises(AccessDeniedError):
        world.service(R.ADMIN, "a-admin").tasks()
    assert world.audit.rows[-1].outcome.value == "denied"


def test_reading_tasks_writes_no_request_and_no_history() -> None:
    world = World()
    ask_about(world, "task-02")
    before = (dict(world.requests.rows), list(world.events.rows))
    world.service(R.PL, "m-pl").tasks()
    assert (dict(world.requests.rows), list(world.events.rows)) == before
