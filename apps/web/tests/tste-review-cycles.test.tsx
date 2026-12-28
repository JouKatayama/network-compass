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
  decisionBy: "2027-01-19T03:00:00Z",
  environment: "synthetic",
  history: [
    { adjustment: "initial", createdAt: "2027-01-18T00:00:00Z", version: 1 },
  ],
  items: [
    {
      blockers: ["NO_SLOT_BEFORE_DUE"],
      due: "2027-01-20T08:00:00Z",
      gapIfConfirmedMin: 120,
      gapMin: 120,
      itemId: "A-DESIGN",
      needMin: 360,
      readiness: "short",
      registration: "in_scope",
      revisedDue: null,
      usableMin: 240,
    },
    {
      blockers: [],
      due: "2027-01-22T08:00:00Z",
      gapIfConfirmedMin: 0,
      gapMin: 0,
      itemId: "B-MIGRATE",
      needMin: 240,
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
  totals: { covered: 1, registered: 2, short: 1, unknown: 0 },
  zone: "Asia/Tokyo",
};

const notFound = () =>
  new Response(
    JSON.stringify({ error: { code: "TSTE_REVIEW_CYCLE_NOT_FOUND" } }),
    { status: 404 },
  );

function open(on: boolean, cycle: unknown, role: "pl" | "staffing" = "pl") {
  setRole(role, "");
  const fetchMock = mockFetch({
    "/api/tste/datasets": { datasets: DATASETS.datasets },
    "/api/tste/datasets/demo-five/review-cycles": () => VIEW,
    "/api/tste/features": { capabilityGraph: false, reviewCycles: on },
    [CYCLE]: cycle,
  });
  renderWithClient(<ReviewCycleScreen />);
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
    expect(rows[0]).toHaveTextContent("120 分");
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
