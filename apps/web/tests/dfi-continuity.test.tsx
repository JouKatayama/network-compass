import {
  cleanup,
  fireEvent,
  screen,
  waitFor,
  within,
} from "@testing-library/react";

import { ContinuityView } from "../features/dfi/continuity-view";
import type { TaskView } from "../lib/api/dfi";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/dfi/continuity",
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
});

function task(
  taskId: string,
  title: string,
  workKind: "preparation" | "dependent" | null,
  continuation: TaskView["continuation"],
  pendingRequestId: string | null = null,
): TaskView {
  return {
    blocked:
      continuation === "waits_for_judgment" ||
      continuation === "unknown_dependency",
    continuation,
    pendingRequestId,
    plan: null,
    readiness: { reasons: ["plan_missing"], state: "unknown" },
    task: { projectRef: "project-demo-a", taskId, title, workKind },
  };
}

const TASKS: TaskView[] = [
  task(
    "task-01",
    "検証手順書の下書き（合成）",
    "preparation",
    "safe_preparation",
    "jdg-1",
  ),
  task(
    "task-02",
    "データセットBの検証実行（合成）",
    "dependent",
    "waits_for_judgment",
    "jdg-1",
  ),
  task("task-03", "環境構築の確認（合成）", null, "unknown_dependency"),
  task("task-04", "報告書の整形（合成）", "preparation", "no_pending_judgment"),
];

function world(extra: Record<string, unknown> = {}, dfi = true) {
  return mockFetch({
    "/api/dfi/features": { analytics: false, dfi },
    "/api/dfi/tasks": { tasks: TASKS },
    "/api/people/me": { displayName: "T", personId: "x" },
    ...extra,
  });
}

const column = (name: RegExp) => screen.getByRole("region", { name });

const PLAN = {
  dependsOn: ["task-02"],
  dueOn: "2099-01-01",
  projectRef: "project-demo-a",
  requiredLevel: "l3" as const,
  taskId: "task-04",
};

function planned(
  state: "ready" | "blocked",
  reasons: TaskView["readiness"]["reasons"] = [],
): TaskView {
  return {
    ...task(
      "task-04",
      "報告書の整形（合成）",
      "preparation",
      "no_pending_judgment",
    ),
    plan: PLAN,
    readiness: { reasons, state },
  };
}

describe("Work that can be done (UI-22, ADR-021 S-2b)", () => {
  it("shows a task as 実行できる only when the backend says it is ready, with what the PL declared", async () => {
    world({
      "/api/dfi/tasks": { tasks: [planned("ready"), ...TASKS.slice(0, 3)] },
    });
    renderWithClient(<ContinuityView />);
    await screen.findAllByTestId("continuity-task");
    const ready = within(column(/^実行できる/));
    const card = ready.getByTestId("continuity-task");
    expect(card).toHaveTextContent("報告書の整形（合成）");
    expect(card).toHaveTextContent("L3 リードの判断");
    expect(card).toHaveTextContent("2099-01-01");
    expect(card).toHaveTextContent("task-02");
    expect(within(card).getByTestId("continuity-readiness")).toHaveTextContent(
      "実行できる",
    );
    // a task is in one column only
    expect(screen.getAllByText("報告書の整形（合成）")).toHaveLength(1);
  });

  it("stops a blocked or unknown task and says why, in words and not by colour", async () => {
    world({
      "/api/dfi/tasks": {
        tasks: [planned("blocked", ["past_due", "dependency_cycle"]), TASKS[2]],
      },
    });
    renderWithClient(<ContinuityView />);
    const cards = await screen.findAllByTestId("continuity-task");
    const text = cards.map((c) => c.textContent).join(" ");
    expect(text).toContain("止める：期限を過ぎている、依存が輪になっている");
    expect(text).toContain("不明のため止める：PL の計画");
    expect(
      within(column(/^実行できる/)).queryByTestId("continuity-task"),
    ).toBeNull();
  });

  it("gives only the PL a form, with L1 to L3 and no L4, and never to anybody else", async () => {
    for (const role of ["member", "peer_reviewer", "sponsor"]) {
      window.sessionStorage.setItem("dfi-role", role);
      world();
      const { unmount } = renderWithClient(<ContinuityView />);
      await screen.findAllByTestId("continuity-task");
      expect(screen.queryByTestId("continuity-plan-form")).toBeNull();
      unmount();
      cleanup();
    }
    window.sessionStorage.setItem("dfi-role", "pl");
    world();
    renderWithClient(<ContinuityView />);
    await screen.findAllByTestId("continuity-task");
    const forms = screen.getAllByTestId("continuity-plan-form");
    expect(forms).toHaveLength(TASKS.length);
    const options = within(forms[0]).getAllByRole("option");
    expect(options.map((o) => o.textContent)).toEqual([
      expect.stringContaining("L1"),
      expect.stringContaining("L2"),
      expect.stringContaining("L3"),
    ]);
    expect(forms[0].textContent).not.toMatch(/L4 正式/);
  });

  it("sends what the PL wrote, as given, to the plan route of that very task (the first card is task-02)", async () => {
    window.sessionStorage.setItem("dfi-role", "pl");
    const fetchMock = world({
      "/api/dfi/tasks/": planned("ready"),
    });
    renderWithClient(<ContinuityView />);
    await screen.findAllByTestId("continuity-task");
    const form = screen.getAllByTestId("continuity-plan-form")[0];
    form.setAttribute("open", "");
    fireEvent.change(within(form).getByLabelText(/先に終えるべき作業/), {
      target: { value: "task-02, task-03" },
    });
    fireEvent.change(within(form).getByLabelText("必要な権限の段階"), {
      target: { value: "l1" },
    });
    fireEvent.change(within(form).getByLabelText("期限"), {
      target: { value: "2099-01-01" },
    });
    fireEvent.click(
      within(form).getByRole("button", { name: "計画を保存する" }),
    );
    await waitFor(() => {
      const call = fetchMock.mock.calls.find(([u]) =>
        String(u).endsWith("/api/dfi/tasks/task-02/plan"),
      );
      expect(call).toBeTruthy();
      expect(JSON.parse(String(call?.[1]?.body))).toEqual({
        dependsOn: ["task-02", "task-03"],
        dueOn: "2099-01-01",
        requiredLevel: "l1",
      });
    });
  });

  it("shows a refusal in words when the plan is not accepted", async () => {
    window.sessionStorage.setItem("dfi-role", "pl");
    world({
      "/api/dfi/tasks/": new Response(
        JSON.stringify({ error: { code: "DFI_INVALID_REQUEST" } }),
        { headers: { "content-type": "application/json" }, status: 422 },
      ),
    });
    renderWithClient(<ContinuityView />);
    await screen.findAllByTestId("continuity-task");
    const form = screen.getAllByTestId("continuity-plan-form")[0];
    form.setAttribute("open", "");
    fireEvent.change(within(form).getByLabelText("期限"), {
      target: { value: "2099-01-01" },
    });
    fireEvent.click(
      within(form).getByRole("button", { name: "計画を保存する" }),
    );
    expect(await within(form).findByRole("alert")).toHaveTextContent(
      "入力内容を確認してください",
    );
  });
});

describe("Work while a judgment is pending (UI-22)", () => {
  it("puts each task in the one column that says how it may go on, with a count", async () => {
    world();
    renderWithClient(<ContinuityView />);
    await screen.findAllByTestId("continuity-task");
    const columns = screen.getAllByTestId("continuity-column");
    expect(columns.map((c) => c.querySelector("h2")?.textContent)).toEqual([
      "判断を待つ （1 件）",
      "判断を待たずに進められる準備作業 （1 件）",
      "依存が不明のため止める （1 件）",
      "判断待ちなし （1 件）",
      "実行できる （0 件）",
    ]);
    expect(
      within(column(/^判断を待つ/)).getByText(
        "データセットBの検証実行（合成）",
      ),
    ).toBeVisible();
    expect(
      within(column(/準備作業/)).getByText("検証手順書の下書き（合成）"),
    ).toBeVisible();
    expect(
      within(column(/依存が不明/)).getByText("環境構築の確認（合成）"),
    ).toBeVisible();
    expect(
      within(column(/^判断待ちなし/)).getByText("報告書の整形（合成）"),
    ).toBeVisible();
  });

  it("never calls a task safe unless it was marked as preparation, and stops one nobody classified", async () => {
    world();
    renderWithClient(<ContinuityView />);
    await screen.findAllByTestId("continuity-task");
    const stopped = within(column(/依存が不明/));
    expect(stopped.getByText("未指定（PL の指定待ち）")).toBeVisible();
    expect(within(column(/準備作業/)).queryByText(/環境構築/)).toBeNull();
  });

  it("writes 情報未確認 for authority, deadline and dependencies, because nothing records them", async () => {
    world();
    renderWithClient(<ContinuityView />);
    const cards = await screen.findAllByTestId("continuity-task");
    for (const card of cards) {
      expect(within(card).getAllByText("情報未確認")).toHaveLength(3);
    }
  });

  it("offers nothing to start, assign or substitute, and links a waiting task to its request only", async () => {
    world();
    renderWithClient(<ContinuityView />);
    await screen.findAllByTestId("continuity-task");
    for (const col of screen.getAllByTestId("continuity-column")) {
      // No control at all in a column: nothing to start, assign or substitute.
      expect(within(col).queryAllByRole("button")).toHaveLength(0);
    }
    const waiting = within(column(/^判断を待つ/));
    expect(
      waiting.getByRole("link", { name: "判断の依頼と記録で見る" }),
    ).toHaveAttribute("href", "/dfi?request=jdg-1");
    expect(within(column(/依存が不明/)).queryByRole("link")).toBeNull();
  });

  it("shows no score, percentage, estimate or recommendation", async () => {
    world();
    renderWithClient(<ContinuityView />);
    await screen.findAllByTestId("continuity-task");
    const text = document.querySelector("main")?.textContent ?? "";
    expect(text).not.toMatch(/%|％|スコア|順位|推奨|実行可能性|遅延|おすすめ/);
  });

  it("says there is nothing to show when there are no tasks, and why a column is empty", async () => {
    world({ "/api/dfi/tasks": { tasks: [] } });
    const { unmount } = renderWithClient(<ContinuityView />);
    expect(
      await screen.findByText("表示できる作業は、ありません。"),
    ).toBeVisible();
    unmount();
    world({ "/api/dfi/tasks": { tasks: [TASKS[0]] } });
    renderWithClient(<ContinuityView />);
    await screen.findAllByTestId("continuity-task");
    expect(screen.getAllByText("該当する作業は、ありません。")).toHaveLength(4);
  });

  it("shows a safe message and a retry when the tasks cannot be read, and a refusal for an administrator", async () => {
    world({ "/api/dfi/tasks": new Response("{}", { status: 500 }) });
    const { unmount } = renderWithClient(<ContinuityView />);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "読み込みに失敗しました",
    );
    expect(screen.getByRole("button", { name: "再試行" })).toBeVisible();
    unmount();
    window.sessionStorage.setItem("dfi-role", "admin");
    world({
      "/api/dfi/tasks": new Response(
        JSON.stringify({ error: { code: "DFI_FORBIDDEN" } }),
        {
          headers: { "content-type": "application/json" },
          status: 403,
        },
      ),
    });
    renderWithClient(<ContinuityView />);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "許可されていません",
    );
    expect(screen.queryByRole("button", { name: "再試行" })).toBeNull();
  });

  it("says Decision Flow is off when it is off, and asks for no tasks", async () => {
    const fetchMock = world({}, false);
    renderWithClient(<ContinuityView />);
    expect(
      await screen.findByText(/判断フローはまだ有効になっていません/),
    ).toBeVisible();
    expect(
      fetchMock.mock.calls.some(([u]) => String(u).includes("/tasks")),
    ).toBe(false);
  });
});
