import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import {
  ReviewCycleScreen,
  SAMPLE_WEEK,
} from "../features/tste/review-cycle-view";
import { DATASETS, mockFetch, renderWithClient, setRole } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/tste/review-cycles",
  useSearchParams: () => new URLSearchParams(),
}));

afterEach(() => {
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
});

const CYCLE = "/api/tste/datasets/demo-five/review-cycles/SYN-2027-W03";

const VIEW = {
  asOf: "2027-01-18T00:00:00Z",
  calendarVersion: "none",
  choicesTotal: 1,
  choicesTried: 1,
  cycleId: "SYN-2027-W03",
  days: [
    { day: "2027-01-18", holiday: false },
    { day: "2027-01-19", holiday: false },
    { day: "2027-01-20", holiday: false },
    { day: "2027-01-21", holiday: false },
    { day: "2027-01-22", holiday: false },
  ],
  decisionBy: "2027-01-19T03:00:00Z",
  environment: "synthetic",
  history: [
    { adjustment: "initial", createdAt: "2027-01-18T00:00:00Z", version: 1 },
  ],
  items: [
    {
      blockers: ["NO_SLOT_BEFORE_DUE"],
      byDay: [{ day: "2027-01-20", minutes: 240 }],
      due: "2027-01-20T08:00:00Z",
      gapIfConfirmedMin: 120,
      gapMin: 120,
      itemId: "A-DESIGN",
      needMin: 360,
      parts: [
        {
          allocatedMin: 0,
          continuous: false,
          gapMin: 120,
          independent: false,
          latest: "2027-01-19T06:00:00Z",
          minutes: 120,
          partId: "A-P",
          reasons: ["NO_SLOT_BEFORE_DUE"],
          requires: [],
          role: "prepare",
          singleAssignee: false,
          windows: [
            {
              confirmed: false,
              minutes: 120,
              source: "support",
              start: "2027-01-19T04:00:00Z",
            },
          ],
        },
        {
          allocatedMin: 240,
          continuous: false,
          gapMin: 0,
          independent: true,
          latest: null,
          minutes: 240,
          partId: "A-R",
          reasons: ["DEPENDENCY_OPEN"],
          requires: ["A-P"],
          role: "review",
          singleAssignee: false,
          windows: [
            {
              confirmed: true,
              minutes: 240,
              source: "planned",
              start: "2027-01-20T00:00:00Z",
            },
          ],
        },
      ],
      readiness: "short",
      registration: "in_scope",
      revisedDue: null,
      usableMin: 240,
    },
    {
      blockers: [],
      byDay: [{ day: "2027-01-21", minutes: 240 }],
      due: "2027-01-22T08:00:00Z",
      gapIfConfirmedMin: 0,
      gapMin: 0,
      itemId: "B-MIGRATE",
      needMin: 240,
      parts: [],
      readiness: "covered",
      registration: "in_scope",
      revisedDue: null,
      usableMin: 240,
    },
  ],
  latestRevision: 1,
  notInScope: [],
  revision: 1,
  search: "infeasible_proven",
  sourceClass: "observed",
  stoppedBecause: null,
  supportConfirmedMin: 0,
  supportUnconfirmedMin: 0,
  totals: {
    covered: 1,
    gapMin: 120,
    needMin: 600,
    registered: 2,
    short: 1,
    unknown: 0,
    usableMin: 480,
  },
  zone: "Asia/Tokyo",
};

const notFound = () =>
  new Response(
    JSON.stringify({ error: { code: "TSTE_REVIEW_CYCLE_NOT_FOUND" } }),
    { status: 404 },
  );

function open(
  on: boolean,
  cycle: unknown,
  role: "pl" | "staffing" = "pl",
  page: "week" | "items" = "week",
) {
  setRole(role, "");
  const fetchMock = mockFetch({
    "/api/tste/datasets": { datasets: DATASETS.datasets },
    "/api/tste/datasets/demo-five/review-cycles": () => VIEW,
    "/api/tste/features": { capabilityGraph: false, reviewCycles: on },
    [CYCLE]: cycle,
  });
  renderWithClient(<ReviewCycleScreen page={page} />);
  return fetchMock;
}

describe("ReviewCycleScreen (ADR-024)", () => {
  it("says the feature is off and asks for nothing while the switch is off", async () => {
    const fetchMock = open(false, VIEW);
    expect(await screen.findByTestId("tste-cycle-off")).toBeInTheDocument();
    const urls = fetchMock.mock.calls.map(([u]) => String(u));
    expect(urls.some((u) => u.includes("review-cycles"))).toBe(false);
  });

  it("shows minutes, states and reasons per deliverable, and no person", async () => {
    open(true, VIEW);
    const rows = await screen.findAllByTestId("tste-cycle-item");
    expect(rows).toHaveLength(2);
    expect(rows[0]).toHaveTextContent("A-DESIGN");
    expect(rows[0]).toHaveTextContent("不足 2 時間");
    expect(rows[0]).toHaveTextContent("足りない");
    expect(rows[0]).toHaveTextContent("期限までに使える確定した時間が無い");
    expect(rows[1]).toHaveTextContent("足りている");
    expect(screen.getByTestId("tste-cycle-search")).toHaveTextContent(
      "与えた時間では足りないことが確かめられた",
    );
    expect(screen.getByTestId("tste-cycle-meta")).toHaveTextContent(
      "架空データ",
    );
    // Shown in the cycle's own zone: 08:00 UTC is 17:00 in Tokyo.
    expect(rows[0]).toHaveTextContent("17:00");
    const page = screen.getByRole("main").textContent ?? "";
    for (const word of ["p-a", "shared-01", "スコア", "ランキング", "点"]) {
      expect(page).not.toContain(word);
    }
  });

  it("shows the totals the API gives and where the confirmed time goes day by day", async () => {
    open(true, VIEW);
    const rows = await screen.findAllByTestId("tste-cycle-day-row");
    expect(rows).toHaveLength(2);
    const a = within(rows[0]!).getAllByRole("cell");
    // Mon..Fri: A gets 4 hours on Wednesday, its due day, and nothing after it counts.
    expect(a.map((c) => c.textContent)).toEqual([
      "—",
      "—",
      "4 時間期限",
      "—",
      "—",
    ]);
    expect(a[4]).toHaveClass("tste-cycle-cell--after");
    expect(screen.getByText("1/20（水）", { selector: "th" })).toBeVisible();
    expect(screen.getByText("2 時間", { selector: "p" })).toBeInTheDocument();
    expect(screen.getByText("8 時間 / 10 時間")).toBeInTheDocument();
  });

  it("lists what needs deciding with the decision deadline and options, light first, deciding nothing", async () => {
    open(true, VIEW);
    const card = await screen.findByTestId("tste-cycle-decide");
    expect(card).toHaveTextContent("A-DESIGN：不足 2 時間");
    expect(card).not.toHaveTextContent("B-MIGRATE");
    expect(card).toHaveTextContent("判断の期限 2027/01/19 12:00");
    const options = within(card).getAllByRole("listitem").slice(1);
    expect(options.map((o) => o.textContent)).toEqual([
      "確認待ちの時間や支援を、確定してもらえるか確かめる",
      "専門家に支援を依頼する（承諾され、時間が確認されるまで数えません）",
      "再計画の期限を置く（当初の期限は変わらずに残ります）",
    ]);
    expect(card).toHaveTextContent("どれを選ぶかは人が決めます");
    expect(within(card).queryByRole("button")).toBeNull();
  });

  it("says nothing needs deciding when every deliverable is covered", async () => {
    open(true, {
      ...VIEW,
      items: VIEW.items.map((i) => ({
        ...i,
        blockers: [],
        gapIfConfirmedMin: 0,
        gapMin: 0,
        readiness: "covered",
      })),
    });
    const card = await screen.findByTestId("tste-cycle-decide");
    expect(card).toHaveTextContent("すべて足りています");
    expect(within(card).queryByRole("list")).toBeNull();
  });

  it("shows each part's conditions and when time is offered, never by whom", async () => {
    open(true, VIEW, "pl", "items");
    expect(
      await screen.findByRole("heading", { level: 1, name: "成果物と条件" }),
    ).toBeInTheDocument();
    const parts = await screen.findAllByTestId("tste-cycle-part");
    expect(parts).toHaveLength(2);
    expect(parts[0]).toHaveTextContent("準備（A-P）・2 時間");
    expect(parts[0]).toHaveTextContent("2027/01/19 15:00 までに終える");
    expect(parts[0]).toHaveTextContent(
      "2027/01/19 13:00〜15:00（2 時間）支援確認待ち（数えない）",
    );
    expect(parts[0]).toHaveTextContent("2 時間 不足");
    expect(parts[1]).toHaveTextContent("先に必要: A-P");
    expect(parts[1]).toHaveTextContent("時間はある・前の作業待ち");
    expect(parts[1]).toHaveTextContent("準備した人とは別の人が行う");
    expect(parts[1]).toHaveTextContent("予定の枠確定");
    const current = screen
      .getByRole("navigation", { name: "レビュー調整の画面" })
      .querySelector('[aria-current="page"]');
    expect(current).toHaveTextContent("成果物と条件");
    const page = screen.getByRole("main").textContent ?? "";
    for (const word of ["p-a", "shared-01", "support:", "スコア"]) {
      expect(page).not.toContain(word);
    }
  });

  it("says when a search stopped short instead of claiming there is no plan", async () => {
    open(true, {
      ...VIEW,
      choicesTotal: 8,
      choicesTried: 2,
      search: "incomplete",
      stoppedBecause: "choice_budget",
    });
    expect(await screen.findByTestId("tste-cycle-search")).toHaveTextContent(
      "途中で打ち切った（解なしとは言えない）（試す組合せの上限に達した。試した組合せ 2 / 8）",
    );
  });

  it("lets a PL register the synthetic reference week when there is none", async () => {
    const fetchMock = open(true, notFound);
    const none = await screen.findByTestId("tste-cycle-none");
    fireEvent.click(
      within(none).getByRole("button", {
        name: "合成の基準週（SYN-2027-W03）を登録する",
      }),
    );
    await waitFor(() => {
      const call = fetchMock.mock.calls.find(
        ([u, init]) =>
          String(u).endsWith("/review-cycles") && init?.method === "POST",
      );
      expect(call).toBeDefined();
      expect(JSON.parse(String(call?.[1]?.body))).toEqual(SAMPLE_WEEK);
    });
    expect(await screen.findAllByTestId("tste-cycle-item")).toHaveLength(2);
  });

  it("offers Staffing no way to register one", async () => {
    open(true, notFound, "staffing");
    const none = await screen.findByTestId("tste-cycle-none");
    expect(within(none).queryByRole("button")).toBeNull();
  });
});
