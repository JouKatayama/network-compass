import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { KpiOverview } from "../features/tste/kpi-overview";
import {
  KPI_DEFINITIONS,
  formatDuration,
  formatIndicator,
} from "../features/tste/kpi-labels";
import type { Indicator, KpiOverview as Kpi } from "../lib/api/tste";
import kpiFive from "./fixtures/tste-kpi-five.json";
import { DATASETS, mockFetch, renderWithClient, setRole } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/tste/overview",
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

const KPI = kpiFive as unknown as Kpi;

afterEach(() => {
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
});

function routes(kpi: Kpi = KPI) {
  return {
    "/api/people/me": new Response("{}", { status: 404 }),
    "/api/tste/datasets/demo-five/kpi": kpi,
    "/api/tste/datasets/demo-extended/kpi": {
      ...kpi,
      basedOnRunAt: null,
      basedOnRunId: null,
      datasetId: "demo-extended",
      runsRecorded: 0,
    },
    "/api/tste/datasets": { datasets: DATASETS.datasets },
  };
}

function fresh(): Kpi {
  return {
    ...KPI,
    basedOnRunAt: null,
    basedOnRunId: null,
    indicators: KPI.indicators.map((i) =>
      i.kind === "not_measured"
        ? i
        : {
            ...i,
            maximum: null,
            minimum: null,
            sampleSize: null,
            value: i.indicatorId === "decisions_recorded" ? 0 : null,
          },
    ),
    runsRecorded: 0,
  };
}

async function open(kpi: Kpi = KPI) {
  const fetchMock = mockFetch(routes(kpi));
  renderWithClient(<KpiOverview />);
  await screen.findByRole(
    "heading",
    { name: /最新の案から計算した値/ },
    { timeout: 5000 },
  );
  return fetchMock;
}

function section(name: RegExp) {
  return screen.getByRole("region", { name });
}

function row(scope: HTMLElement, label: RegExp) {
  return within(scope).getByRole("row", { name: label });
}

describe("KpiOverview — what each number is", () => {
  it("says up front that these are estimates and records, not results", async () => {
    await open();
    expect(
      screen.getByText(/業務上の成果・実績ではありません/),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Shadow Mode（実配置への書き込みなし）"),
    ).toBeInTheDocument();
    expect(screen.getByText("架空データ")).toBeInTheDocument();
  });

  it("separates computed figures, recorded figures and what is not measured", async () => {
    await open();
    for (const name of [
      /^試算 最新の案から計算した値/,
      /^記録 この環境の操作から数えた値/,
      /^未計測 測っていない指標/,
    ]) {
      expect(section(name)).toBeInTheDocument();
    }
    const computed = section(/最新の案から計算した値/);
    expect(row(computed, /提案できた案の数/)).toHaveTextContent("2 案");
    expect(row(computed, /検証済みスキル充足率/)).toHaveTextContent(
      "63%〜100%",
    );
    expect(row(computed, /確認待ち・承認待ちの項目数/)).toHaveTextContent(
      "2〜5 件",
    );
    expect(row(computed, /必須 Role が埋まらない案の数/)).toHaveTextContent(
      "0 案",
    );
  });

  it("shows the sample size next to a recorded figure", async () => {
    await open();
    const recorded = section(/この環境の操作から数えた値/);
    expect(row(recorded, /決裁までの時間/)).toHaveTextContent("5 分 45 秒");
    expect(row(recorded, /決裁までの時間/)).toHaveTextContent("n=2");
    expect(row(recorded, /支援依頼の承諾率/)).toHaveTextContent("50%");
    expect(row(recorded, /回答があるまでの時間/)).toHaveTextContent(
      "1 時間 2 分",
    );
    expect(row(recorded, /決裁の記録数/)).toHaveTextContent("4 件");
  });

  it("names the run the computed figures come from", async () => {
    await open();
    expect(screen.getByText(/最新の案: run-aaa111/)).toBeInTheDocument();
    expect(screen.getByText(/案の生成: 3 回/)).toBeInTheDocument();
  });
});

describe("KpiOverview — never a number that was not measured", () => {
  it("shows 未計測 for every unmeasured indicator and not one digit", async () => {
    await open();
    const unmeasured = section(/測っていない指標/);
    const rows = within(unmeasured).getAllByRole("row").slice(1);
    expect(rows).toHaveLength(6);
    for (const r of rows) {
      const cells = within(r).getAllByRole("cell");
      expect(cells[0]).toHaveTextContent(/^未計測$/);
      expect(cells[0]?.textContent).not.toMatch(/\d/);
    }
  });

  it("explains what would be needed to measure each one", async () => {
    await open();
    const unmeasured = section(/測っていない指標/);
    expect(row(unmeasured, /財務効果/)).toHaveTextContent("Finance");
    expect(row(unmeasured, /本人の納得度/)).toHaveTextContent("推測はしません");
    expect(row(unmeasured, /役立った/)).toHaveTextContent("実績ではありません");
  });

  it("shows 未計測, not zero, when nothing has been run or decided yet", async () => {
    await open(fresh());
    expect(
      screen.getByText(/まだ案が生成されていないため、試算はありません/),
    ).toBeInTheDocument();
    const computed = section(/最新の案から計算した値/);
    for (const label of [
      /提案できた案の数/,
      /検証済みスキル充足率/,
      /必須 Role が埋まらない案の数/,
    ]) {
      expect(row(computed, label)).toHaveTextContent("未計測");
    }
    const recorded = section(/この環境の操作から数えた値/);
    expect(row(recorded, /決裁までの時間/)).toHaveTextContent("未計測");
    expect(row(recorded, /決裁までの時間/)).not.toHaveTextContent("n=");
    expect(row(recorded, /支援依頼の承諾率/)).toHaveTextContent("未計測");
  });

  it("keeps a real zero count as a number", async () => {
    await open(fresh());
    expect(
      row(section(/この環境の操作から数えた値/), /決裁の記録数/),
    ).toHaveTextContent("0 件");
  });

  it("does not guess a name for an indicator it does not know", async () => {
    const unknown = {
      ...KPI,
      indicators: [
        ...KPI.indicators,
        {
          indicatorId: "something_new",
          kind: "recorded",
          maximum: null,
          minimum: null,
          sampleSize: null,
          value: null,
        },
      ],
    } as unknown as Kpi;
    await open(unknown);
    expect(screen.getByText("（定義が未登録の指標です）")).toBeInTheDocument();
  });
});

describe("KpiOverview — dataset, errors and roles", () => {
  it("asks for the chosen dataset", async () => {
    const fetchMock = await open();
    fireEvent.change(screen.getByLabelText("データセット"), {
      target: { value: "demo-extended" },
    });
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(([url]) =>
          String(url).includes("/datasets/demo-extended/kpi"),
        ),
      ).toBe(true),
    );
    expect(
      await screen.findByText(/まだ案が生成されていないため/),
    ).toBeInTheDocument();
  });

  it("shows a safe message when the role is refused", async () => {
    mockFetch({
      ...routes(),
      "/api/tste/datasets/demo-five/kpi": new Response(
        JSON.stringify({ error: { code: "TSTE_FORBIDDEN" } }),
        { status: 403 },
      ),
    });
    renderWithClient(<KpiOverview />);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "このロールには、この操作は許可されていません。",
    );
  });

  it.each(["member", "admin"])(
    "tells %s it cannot use this screen",
    async (who) => {
      setRole(who, who === "member" ? "p-a" : "");
      const fetchMock = mockFetch(routes());
      renderWithClient(<KpiOverview />);
      expect(await screen.findByRole("note")).toHaveTextContent(
        "「Executive Overview」は、いまのロール",
      );
      await new Promise((resolve) => setTimeout(resolve, 50));
      const asked = fetchMock.mock.calls
        .map(([url]) => String(url))
        .filter((url) => url.startsWith("/api/tste"));
      expect(asked).toEqual([]);
    },
  );
});

describe("kpi-labels", () => {
  it("has a definition for every indicator the server can send", () => {
    const sent = KPI.indicators.map((i) => i.indicatorId).sort();
    expect(Object.keys(KPI_DEFINITIONS).sort()).toEqual(sent);
  });

  it.each([
    [0, "0 秒"],
    [59.4, "59 秒"],
    [60, "1 分 0 秒"],
    [345, "5 分 45 秒"],
    [3600, "1 時間 0 分"],
    [3720, "1 時間 2 分"],
  ])("formats %s seconds as %s", (seconds, text) => {
    expect(formatDuration(seconds)).toBe(text);
  });

  it("collapses a range whose ends are equal and leaves a missing one as null", () => {
    const base: Indicator = {
      indicatorId: "unconfirmed_items",
      kind: "computed",
      maximum: 3,
      minimum: 3,
      sampleSize: null,
      value: null,
    };
    expect(formatIndicator(base)).toBe("3 件");
    expect(
      formatIndicator({ ...base, maximum: null, minimum: null }),
    ).toBeNull();
  });
});
