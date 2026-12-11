import { cleanup, screen, within } from "@testing-library/react";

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
    ).toHaveAttribute("href", "/dfi");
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
    expect(screen.getAllByText("該当する作業は、ありません。")).toHaveLength(3);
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
