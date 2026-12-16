import { cleanup, screen } from "@testing-library/react";

import { AnalyticsView } from "../features/dfi/analytics-view";
import { DfiWorkspace } from "../features/dfi/dfi-workspace";
import type { AnalyticsCell, AnalyticsReport } from "../lib/api/dfi";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/dfi",
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

function cell(c: Partial<AnalyticsCell> = {}): AnalyticsCell {
  return {
    decisionType: "verification_scope_change",
    escalated: 1,
    medianHoursToRecord: 2.5,
    open: 1,
    overdue: 0,
    attention: ["escalated"],
    recorded: 2,
    returned: 0,
    submitted: 4,
    suppressed: false,
    withdrawn: 1,
    ...c,
  };
}

function report(r: Partial<AnalyticsReport> = {}): AnalyticsReport {
  return {
    cells: [cell()],
    minCell: null,
    notice:
      "少数セルの閾値が未決定です（DR-29）。この表示は合成データ専用で、実データには使えません。",
    periodEnd: "2026-12-10",
    periodStart: "2026-12-01",
    thresholdDecided: false,
    ...r,
  };
}

function routes(analytics: boolean, data: AnalyticsReport = report()) {
  return {
    "/api/dfi/features": { analytics, dfi: true },
    "/api/dfi/sources": { sources: [] },
    "/api/dfi/tasks": { tasks: [] },
    "/api/dfi/analytics": data,
    "/api/dfi/requests": { requests: [] },
    "/api/people/me": new Response("{}", { status: 404 }),
  };
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
});

async function asRole(role: string) {
  window.sessionStorage.setItem("dfi-role", role);
}

describe("process analysis", () => {
  it("shows the table and the notice that the threshold is undecided", async () => {
    await asRole("pl");
    mockFetch(routes(true));
    renderWithClient(<AnalyticsView />);
    const table = await screen.findByRole("table", {
      name: "判断の種類ごとの集計",
    });
    expect(table).toHaveTextContent("検証対象の範囲の変更");
    expect(table).toHaveTextContent("2.5");
    expect(await screen.findByText(/閾値が未決定です/)).toBeInTheDocument();
  });

  it("says nothing about people and publishes no overall total", async () => {
    await asRole("sponsor");
    mockFetch(routes(true));
    renderWithClient(<AnalyticsView />);
    const table = await screen.findByRole("table", {
      name: "判断の種類ごとの集計",
    });
    const panel = table.closest("section")!;
    expect(panel).toHaveTextContent("人・役割・審査者ごとの数字は作りません");
    expect(panel).not.toHaveTextContent(
      /合計(?!.*逆算)|ランキング|順位|スコア/,
    );
    expect(panel.querySelector("th")?.textContent).toBe("判断の種類");
  });

  it("shows a suppressed cell as such, with no numbers", async () => {
    await asRole("pl");
    const hidden = cell({
      attention: null,
      escalated: null,
      medianHoursToRecord: null,
      open: null,
      overdue: null,
      recorded: null,
      returned: null,
      submitted: null,
      suppressed: true,
      withdrawn: null,
    });
    mockFetch(
      routes(
        true,
        report({
          cells: [hidden],
          minCell: 5,
          notice: null,
          thresholdDecided: true,
        }),
      ),
    );
    renderWithClient(<AnalyticsView />);
    const table = await screen.findByRole("table", {
      name: "判断の種類ごとの集計",
    });
    expect(table).toHaveTextContent("人が特定されないよう非表示");
    expect(table.querySelectorAll("td")).toHaveLength(2);
    expect(screen.queryByText(/閾値が未決定です/)).toBeNull();
  });

  it("shows a hidden sub-count as hidden, never as zero", async () => {
    await asRole("pl");
    mockFetch(
      routes(true, report({ cells: [cell({ escalated: null, overdue: 0 })] })),
    );
    renderWithClient(<AnalyticsView />);
    const table = await screen.findByRole("table", {
      name: "判断の種類ごとの集計",
    });
    expect(table).toHaveTextContent("非表示");
    const cells = [...table.querySelectorAll("tbody td")].map(
      (td) => td.textContent,
    );
    expect(cells[5]).toBe("0");
    expect(cells[6]).toBe("非表示");
  });

  it("adds the requests sent back, the period and where to look, from shown numbers", async () => {
    await asRole("pl");
    mockFetch(
      routes(
        true,
        report({
          cells: [cell({ attention: ["overdue", "returned"], returned: 3 })],
        }),
      ),
    );
    renderWithClient(<AnalyticsView />);
    const table = await screen.findByRole("table", {
      name: "判断の種類ごとの集計",
    });
    const heads = [...table.querySelectorAll("th")].map((th) => th.textContent);
    expect(heads).toContain("差戻し（追加情報の依頼）");
    expect(heads).toContain("見直す場所");
    const cells = [...table.querySelectorAll("tbody td")].map(
      (td) => td.textContent,
    );
    expect(cells[7]).toBe("3");
    expect(cells[9]).toBe(
      "期限を過ぎた依頼がある／追加の情報を求められた（依頼時の情報が足りない）",
    );
    expect(screen.getByTestId("dfi-analytics-period")).toHaveTextContent(
      "2026-12-01 〜 2026-12-10",
    );
  });

  it("says there is no period yet when nothing is counted", async () => {
    await asRole("pl");
    mockFetch(
      routes(true, report({ cells: [], periodEnd: null, periodStart: null })),
    );
    renderWithClient(<AnalyticsView />);
    expect(
      await screen.findByText("対象期間: 集計できる依頼がまだありません"),
    ).toBeVisible();
  });

  it("is a page of its own, linked from the workspace for a PL", async () => {
    await asRole("pl");
    const fetchMock = mockFetch(routes(true));
    renderWithClient(<DfiWorkspace />);
    const link = await screen.findByTestId("dfi-analytics-link");
    expect(link.querySelector("a")?.getAttribute("href")).toBe(
      "/dfi/analytics",
    );
    expect(screen.queryByText("判断の種類ごとの集計")).toBeNull();
    expect(
      fetchMock.mock.calls.some(([url]) => String(url).includes("/analytics")),
    ).toBe(false);
  });

  it("is not on the page without its own flag", async () => {
    await asRole("pl");
    const fetchMock = mockFetch(routes(false));
    renderWithClient(<AnalyticsView />);
    expect(await screen.findByText(/まだ有効になっていません/)).toBeVisible();
    expect(
      fetchMock.mock.calls.some(([url]) => String(url).includes("/analytics")),
    ).toBe(false);
  });

  it.each(["member", "peer_reviewer", "admin"])(
    "is not asked for by a %s",
    async (role) => {
      await asRole(role);
      const fetchMock = mockFetch(routes(true));
      renderWithClient(<AnalyticsView />);
      expect(
        await screen.findByText(
          "この集計を見られるのは、PL とスポンサーのロールです。",
        ),
      ).toBeVisible();
      expect(
        fetchMock.mock.calls.some(([url]) =>
          String(url).includes("/analytics"),
        ),
      ).toBe(false);
    },
  );

  it.each(["member", "admin"])(
    "has no link on the workspace of a %s",
    async (role) => {
      await asRole(role);
      mockFetch({ ...routes(true), "/api/dfi/audit": { events: [] } });
      renderWithClient(<DfiWorkspace />);
      await screen.findByText(
        role === "admin" ? "アクセスの記録（監査）" : "下書きとして作る",
      );
      expect(screen.queryByTestId("dfi-analytics-link")).toBeNull();
    },
  );
});
