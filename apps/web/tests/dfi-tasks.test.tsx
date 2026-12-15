import { cleanup, screen } from "@testing-library/react";

import { DfiWorkspace } from "../features/dfi/dfi-workspace";
import type { TaskView } from "../lib/api/dfi";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/dfi",
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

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
];

function routes(extra: Record<string, unknown> = {}) {
  return {
    "/api/dfi/features": { dfi: true },
    "/api/dfi/sources": { sources: [] },
    "/api/dfi/tasks": { tasks: TASKS },
    "/api/dfi/requests": { requests: [] },
    "/api/people/me": new Response("{}", { status: 404 }),
    ...extra,
  };
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
});

describe("work that can continue", () => {
  it("shows each task with how it is treated, and stops the ones nobody classified", async () => {
    mockFetch(routes());
    renderWithClient(<DfiWorkspace />);
    const table = await screen.findByRole("table", {
      name: "作業ごとの進め方",
    });
    expect(table).toHaveTextContent("判断を待たずに進められる準備作業");
    expect(table).toHaveTextContent("判断を待つ");
    expect(table).toHaveTextContent("依存が不明のため止める");
    expect(table).toHaveTextContent("未指定（PL の指定待ち）");
  });

  it("never calls an unclassified or dependent task safe", async () => {
    mockFetch(routes());
    renderWithClient(<DfiWorkspace />);
    await screen.findByRole("table", { name: "作業ごとの進め方" });
    const rows = screen.getAllByRole("row");
    const row = (title: string) =>
      rows.find((r) => r.textContent?.includes(title))!;
    expect(row("環境構築の確認")).not.toHaveTextContent("進められる");
    expect(row("データセットBの検証実行")).not.toHaveTextContent("進められる");
    expect(row("検証手順書の下書き")).toHaveTextContent("進められる");
  });

  it("opens the waiting request only when the server gave its id", async () => {
    mockFetch(routes());
    renderWithClient(<DfiWorkspace />);
    await screen.findByRole("table", { name: "作業ごとの進め方" });
    expect(screen.getAllByRole("button", { name: "依頼を開く" })).toHaveLength(
      2,
    );
    const unknown = screen
      .getAllByRole("row")
      .find((r) => r.textContent?.includes("環境構築の確認"))!;
    expect(unknown.querySelector("button")).toBeNull();
  });

  it("offers no way to change a task or to start work", async () => {
    mockFetch(routes());
    renderWithClient(<DfiWorkspace />);
    const table = await screen.findByRole("table", {
      name: "作業ごとの進め方",
    });
    expect(table.querySelectorAll("select, input, textarea")).toHaveLength(0);
    expect(screen.queryByRole("button", { name: /開始|実行|着手/ })).toBeNull();
  });

  it("is absent for an administrator", async () => {
    window.sessionStorage.setItem("dfi-role", "admin");
    mockFetch(routes({ "/api/dfi/audit": { events: [] } }));
    renderWithClient(<DfiWorkspace />);
    await screen.findByText("アクセスの記録（監査）");
    expect(screen.queryByText("判断を待つ間に進められる作業")).toBeNull();
  });
});
