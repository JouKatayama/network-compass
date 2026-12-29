"""ADR-021 S-2b: what a PL declares about a task, and when "can be done" is allowed to be said."""

from datetime import date
from typing import Any

import pytest
from pydantic import ValidationError

from app.dfi.application.access import AccessDeniedError
from app.dfi.application.service import UnknownTaskError
from app.dfi.application.views import PlanBody
from app.dfi.domain.enums import JudgmentLevel, JudgmentStatus
from app.dfi.domain.governance import DfiAction, DfiRole, is_allowed
from app.dfi.domain.work import (
    MAX_DEPENDENCIES,
    Readiness,
    ReadinessReason,
    Task,
    TaskPlan,
    WorkKind,
    assess_readiness,
    would_cycle,
)
from tests.dfi.fakes import World
from tests.dfi.support import pending
from tests.dfi.test_api import BASE, MEMBER, PL, make_client, who

TODAY = date(2026, 12, 15)
R = ReadinessReason


def t(task_id: str, kind: WorkKind | None = WorkKind.PREPARATION, project: str = "p1") -> Task:
    return Task(task_id=task_id, project_ref=project, title="作業（合成）", work_kind=kind)


def plan(
    task_id: str,
    depends_on: tuple[str, ...] = (),
    level: JudgmentLevel = JudgmentLevel.L2,
    due: date = date(2026, 12, 31),
    project: str = "p1",
) -> TaskPlan:
    return TaskPlan(
        task_id=task_id,
        project_ref=project,
        depends_on=depends_on,
        required_level=level,
        due_on=due,
    )


def ready(task: Task, tasks: tuple[Task, ...], plans: list[TaskPlan], requests: tuple = ()):  # type: ignore[no-untyped-def,type-arg]
    return assess_readiness(
        task, tasks=tasks, plans={p.task_id: p for p in plans}, requests=requests, today=TODAY
    )


def waiting_on(task_id: str, project: str = "p1"):  # type: ignore[no-untyped-def]
    return pending().model_copy(
        update={
            "task_ref": task_id,
            "project_ref": project,
            "status": JudgmentStatus.PENDING_REVIEW,
        }
    )


# ---- the plan itself ----


def test_a_plan_can_never_require_the_formal_route() -> None:
    with pytest.raises(ValidationError):
        plan("a", level=JudgmentLevel.L4)
    for level in (JudgmentLevel.L1, JudgmentLevel.L2, JudgmentLevel.L3):
        assert plan("a", level=level).required_level is level


def test_a_plan_refuses_a_self_dependency_a_repeat_and_too_many() -> None:
    with pytest.raises(ValidationError):
        plan("a", ("a",))
    with pytest.raises(ValidationError):
        plan("a", ("b", "b"))
    with pytest.raises(ValidationError):
        plan("a", tuple(f"d{i}" for i in range(MAX_DEPENDENCIES + 1)))


# ---- when it can be said that work can be done ----


def test_a_task_with_no_plan_is_unknown_and_never_ready() -> None:
    a = t("a")
    result = ready(a, (a,), [])
    assert result.state is Readiness.UNKNOWN
    assert R.PLAN_MISSING in result.reasons


def test_a_task_whose_kind_nobody_set_is_unknown_even_with_a_plan() -> None:
    a = t("a", kind=None)
    result = ready(a, (a,), [plan("a")])
    assert result.state is Readiness.UNKNOWN
    assert result.reasons == (R.KIND_UNKNOWN,)


def test_a_complete_plan_with_nothing_in_the_way_is_ready() -> None:
    a, b = t("a"), t("b")
    result = ready(a, (a, b), [plan("a", ("b",)), plan("b")])
    assert (result.state, result.reasons) == (Readiness.READY, ())


def test_past_the_due_date_blocks_and_the_day_itself_does_not() -> None:
    a = t("a")
    assert ready(a, (a,), [plan("a", due=TODAY)]).state is Readiness.READY
    late = ready(a, (a,), [plan("a", due=date(2026, 12, 14))])
    assert (late.state, late.reasons) == (Readiness.BLOCKED, (R.PAST_DUE,))


def test_a_dependency_that_is_missing_elsewhere_or_unplanned_blocks() -> None:
    a, b, other = t("a"), t("b"), t("x", project="p2")
    assert R.DEPENDENCY_UNKNOWN in ready(a, (a,), [plan("a", ("nope",))]).reasons
    assert R.DEPENDENCY_UNKNOWN in ready(a, (a, b), [plan("a", ("b",))]).reasons  # b has no plan
    across = ready(a, (a, other), [plan("a", ("x",)), plan("x", project="p2")])
    assert (across.state, across.reasons) == (Readiness.BLOCKED, (R.DEPENDENCY_UNKNOWN,))


def test_a_dependency_with_an_open_judgment_blocks() -> None:
    a, b = t("a"), t("b")
    result = ready(a, (a, b), [plan("a", ("b",)), plan("b")], (waiting_on("b"),))
    assert (result.state, result.reasons) == (Readiness.BLOCKED, (R.DEPENDENCY_WAITING,))


def test_a_task_that_builds_on_an_open_judgment_waits_but_preparation_does_not() -> None:
    dependent, prep = t("a", WorkKind.DEPENDENT), t("b")
    tasks = (dependent, prep)
    plans = [plan("a"), plan("b")]
    requests = (waiting_on("a"), waiting_on("b"))
    assert ready(dependent, tasks, plans, requests).reasons == (R.WAITS_FOR_JUDGMENT,)
    assert ready(prep, tasks, plans, requests).state is Readiness.READY


def test_a_loop_blocks_every_task_in_it_and_a_task_that_leads_into_it() -> None:
    a, b, c = t("a"), t("b"), t("c")
    plans = [plan("a", ("b",)), plan("b", ("a",)), plan("c", ("a",))]
    for task in (a, b, c):
        result = ready(task, (a, b, c), plans)
        assert result.state is Readiness.BLOCKED
        assert R.DEPENDENCY_CYCLE in result.reasons


def test_would_cycle_counts_what_is_stored() -> None:
    stored = {"b": plan("b", ("c",)), "c": plan("c")}
    assert would_cycle("c", ("b",), stored) is True
    assert would_cycle("a", ("b",), stored) is False
    assert would_cycle("a", (), stored) is False


# ---- who may write ----


def test_only_the_pl_may_plan_a_task() -> None:
    for role in DfiRole:
        assert is_allowed(role, DfiAction.PLAN_TASK) is (role is DfiRole.PL)


def _world() -> World:
    world = World()
    world.tasks = (t("a"), t("b"), t("c"), t("x", project="p2"))
    return world


BODY = PlanBody(depends_on=("b",), required_level=JudgmentLevel.L2, due_on=date(2099, 1, 1))


def test_nobody_but_the_pl_can_write_or_clear_and_nothing_is_saved() -> None:
    world = _world()
    for role in (DfiRole.MEMBER, DfiRole.PEER_REVIEWER, DfiRole.SPONSOR, DfiRole.ADMIN):
        with pytest.raises(AccessDeniedError):
            world.service(role, "someone").plan_task("a", BODY)
        with pytest.raises(AccessDeniedError):
            world.service(role, "someone").clear_plan("a")
    assert world.plans.rows == {}


def test_the_pl_writes_a_plan_and_the_project_comes_from_the_task() -> None:
    world = _world()
    view = world.service(DfiRole.PL, "m-pl").plan_task("x", BODY)
    assert view.plan is not None
    assert view.plan.project_ref == "p2"
    assert view.plan.depends_on == ("b",)
    assert view.readiness.state is Readiness.BLOCKED  # b is in another project


def test_a_loop_is_refused_and_leaves_what_was_stored() -> None:
    world = _world()
    service = world.service(DfiRole.PL, "m-pl")
    service.plan_task(
        "b", PlanBody(depends_on=("c",), required_level=JudgmentLevel.L1, due_on=date(2099, 1, 1))
    )
    with pytest.raises(ValueError, match="loop"):
        service.plan_task(
            "c",
            PlanBody(depends_on=("b",), required_level=JudgmentLevel.L1, due_on=date(2099, 1, 1)),
        )
    assert set(world.plans.rows) == {"b"}


def test_the_formal_route_cannot_be_chosen() -> None:
    world = _world()
    with pytest.raises(ValueError):
        world.service(DfiRole.PL, "m-pl").plan_task(
            "a", PlanBody(required_level=JudgmentLevel.L4, due_on=date(2099, 1, 1))
        )
    assert world.plans.rows == {}


def test_an_unknown_task_is_not_found_and_clearing_goes_back_to_unknown() -> None:
    world = _world()
    service = world.service(DfiRole.PL, "m-pl")
    with pytest.raises(UnknownTaskError):
        service.plan_task("nope", BODY)
    service.plan_task("a", BODY)
    cleared = service.clear_plan("a")
    assert cleared.plan is None
    assert cleared.readiness.state is Readiness.UNKNOWN
    assert world.plans.rows == {}


def test_the_audit_holds_codes_only() -> None:
    world = _world()
    world.service(DfiRole.PL, "m-pl").plan_task("a", BODY)
    rows = [e for e in world.audit.rows if e.action is DfiAction.PLAN_TASK]
    assert rows and all(e.detail == "plan" and e.target_id == "a" for e in rows)
    assert "2099" not in " ".join(e.model_dump_json() for e in world.audit.rows)


def test_a_reader_sees_the_plan_and_the_result_for_every_task() -> None:
    world = _world()
    world.service(DfiRole.PL, "m-pl").plan_task("a", BODY)
    seen = {v.task.task_id: v for v in world.service(DfiRole.MEMBER, "m-1").tasks()}
    assert seen["a"].plan is not None and seen["b"].plan is None
    assert seen["b"].readiness.state is Readiness.UNKNOWN


# ---- over HTTP, with the real store ----


def _plan_body(**changes: Any) -> dict[str, Any]:
    return {"dependsOn": [], "requiredLevel": "l2", "dueOn": "2099-01-01", **changes}


def test_over_http_the_pl_plans_and_a_reader_sees_it_ready() -> None:
    client = next(make_client())
    done = client.post(f"{BASE}/tasks/task-01/plan", json=_plan_body(), headers=PL)
    assert done.status_code == 200
    assert done.json()["readiness"]["state"] == "ready"
    tasks = client.get(f"{BASE}/tasks", headers=MEMBER).json()["tasks"]
    by_id = {x["task"]["taskId"]: x for x in tasks}
    assert by_id["task-01"]["plan"]["requiredLevel"] == "l2"
    assert by_id["task-02"]["plan"] is None
    assert by_id["task-02"]["readiness"]["state"] == "unknown"
    assert by_id["task-03"]["readiness"]["state"] == "unknown"  # no plan and no kind


def test_over_http_refusals_are_plain() -> None:
    client = next(make_client())
    url = f"{BASE}/tasks/task-01/plan"
    assert client.post(url, json=_plan_body(), headers=MEMBER).status_code == 403
    assert client.post(url, json=_plan_body(), headers=who("admin", "a")).status_code == 403
    assert client.post(url, json=_plan_body(requiredLevel="l4"), headers=PL).status_code == 422
    assert client.post(url, json=_plan_body(dependsOn=["task-01"]), headers=PL).status_code == 422
    assert client.post(url, json=_plan_body(extra=1), headers=PL).status_code == 422
    unknown = client.post(f"{BASE}/tasks/nope/plan", json=_plan_body(), headers=PL)
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "DFI_TASK_NOT_FOUND"
    assert client.post(f"{BASE}/tasks/task-01/plan/clear", headers=MEMBER).status_code == 403
    tasks = client.get(f"{BASE}/tasks", headers=MEMBER).json()["tasks"]
    assert all(x["plan"] is None for x in tasks)


def test_over_http_a_loop_is_refused_and_clearing_returns_to_unknown() -> None:
    client = next(make_client())
    one = client.post(
        f"{BASE}/tasks/task-01/plan", json=_plan_body(dependsOn=["task-02"]), headers=PL
    )
    assert one.status_code == 200
    assert one.json()["readiness"]["reasons"] == ["dependency_unknown"]
    loop = client.post(
        f"{BASE}/tasks/task-02/plan", json=_plan_body(dependsOn=["task-01"]), headers=PL
    )
    assert loop.status_code == 422
    cleared = client.post(f"{BASE}/tasks/task-01/plan/clear", headers=PL)
    assert cleared.status_code == 200
    assert cleared.json()["plan"] is None and cleared.json()["readiness"]["state"] == "unknown"
