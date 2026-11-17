import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import {
  CompareDiffSection,
  ReplanDiffSection,
} from "../features/tste/capability-diff-panel";
import type { ProjectionDiff, Scenario, StoredRun } from "../lib/api/tste";
import diffOptions from "./fixtures/tste-diff-options.json";
import diffRealign from "./fixtures/tste-diff-realign.json";
import diffSame from "./fixtures/tste-diff-same.json";
import { cloneRun, mockFetch, renderWithClient } from "./tste-helpers";

const OPTIONS = diffOptions as unknown as ProjectionDiff;
const REALIGN = diffRealign as unknown as ProjectionDiff;
const SAME = diffSame as unknown as ProjectionDiff;
const DIFF_PATH = "/api/tste/capability-graph/diff";

afterEach(() => {
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
});

function routes(extra: Record<string, unknown> = {}, on = true) {
  return {
    "/api/tste/features": { capabilityGraph: on },
    [DIFF_PATH]: OPTIONS,
    ...extra,
  };
}

const asked = (fetchMock: ReturnType<typeof mockFetch>) =>
  fetchMock.mock.calls.map(([url]) => String(url));

const scenarios = (): Scenario[] => cloneRun().run.scenarios.slice(0, 2);

async function openCompare(extra: Record<string, unknown> = {}) {
  const fetchMock = mockFetch(routes(extra));
  renderWithClient(
    <CompareDiffSection runId="run-1" scenarios={scenarios()} />,
  );
  fireEvent.click(
    await screen.findByRole("button", { name: "能力の違いを表示" }),
  );
  return fetchMock;
}

describe("CompareDiffSection — only when it can be useful", () => {
  it("shows nothing when the feature is off", async () => {
    const fetchMock = mockFetch(routes({}, false));
    renderWithClient(
      <CompareDiffSection runId="run-1" scenarios={scenarios()} />,
    );
    await waitFor(() =>
      expect(asked(fetchMock)).toContain("/api/tste/features"),
    );
    await new Promise((resolve) => setTimeout(resolve, 30));
    expect(screen.queryByText(/能力の違い/)).toBeNull();
    expect(asked(fetchMock).filter((u) => u.includes("diff"))).toEqual([]);
  });

  it("shows nothing while the feature check is still pending", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => new Promise<Response>(() => undefined)),
    );
    renderWithClient(
      <CompareDiffSection runId="run-1" scenarios={scenarios()} />,
    );
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(screen.queryByText(/能力の違い/)).toBeNull();
  });

  it("shows nothing until two scenarios are being compared", async () => {
    const fetchMock = mockFetch(routes());
    renderWithClient(
      <CompareDiffSection runId="run-1" scenarios={scenarios().slice(0, 1)} />,
    );
    await waitFor(() =>
      expect(asked(fetchMock)).toContain("/api/tste/features"),
    );
    await new Promise((resolve) => setTimeout(resolve, 30));
    expect(screen.queryByText(/能力の違い/)).toBeNull();
  });

  it("asks nothing until the person opens it, then asks for the first against the second", async () => {
    const fetchMock = mockFetch(routes());
    renderWithClient(
      <CompareDiffSection runId="run-1" scenarios={scenarios()} />,
    );
    const open = await screen.findByRole("button", {
      name: "能力の違いを表示",
    });
    expect(open).toHaveAttribute("aria-expanded", "false");
    expect(asked(fetchMock).filter((u) => u.includes("diff"))).toEqual([]);
    fireEvent.click(open);
    await screen.findByText(/実行可否/);
    const [first, second] = scenarios();
    const url = new URL(
      asked(fetchMock).find((u) => u.includes("diff")) ?? "",
      "http://localhost",
    );
    expect(Object.fromEntries(url.searchParams)).toEqual({
      fromRunId: "run-1",
      fromScenarioId: first?.scenarioId,
      toRunId: "run-1",
      toScenarioId: second?.scenarioId,
    });
  });
});

describe("CompareDiffSection — what it says", () => {
  it("states what changed for each role, with both sides", async () => {
    await openCompare();
    const ai = (await screen.findByText("AI設計")).closest("li") as HTMLElement;
    expect(
      within(ai).getByText("担当: Cさん（架空） → Aさん（架空）"),
    ).toBeInTheDocument();
    const customer = screen.getByText("顧客調整").closest("li") as HTMLElement;
    expect(
      within(customer).getByText(/判定: 充足 → 確認待ち/),
    ).toBeInTheDocument();
    expect(
      within(customer).getByText(/スキル ROL-CUSTCOORD: 充足 → 未確認/),
    ).toBeInTheDocument();
  });

  it("reports a support request that no longer applies, and keeps pending as pending", async () => {
    await openCompare();
    expect(
      await screen.findByText(
        /Aさん（架空）の支援: 外れた（承諾待ち（確定扱いにしない））/,
      ),
    ).toBeInTheDocument();
    expect(screen.queryByText(/承諾済み/)).toBeNull();
  });

  it("gives the totals before and after, and how many roles did not change", async () => {
    await openCompare();
    await screen.findByText(/実行可否/);
    expect(screen.getByText(/スキルの状態:/)).toHaveTextContent("充足 4 → 3");
    expect(screen.getByText(/スキルの状態:/)).toHaveTextContent("未確認 0 → 2");
    expect(screen.getByText(/承諾待ちの支援 1 → 0/)).toHaveTextContent(
      "変わらない Role 1 件",
    );
  });

  it("says plainly when nothing differs", async () => {
    await openCompare({ [DIFF_PATH]: SAME });
    expect(
      await screen.findByText("能力・担当・支援に違いはありません。"),
    ).toBeInTheDocument();
  });

  it("shows added assets exactly as usable as they are", async () => {
    await openCompare({ [DIFF_PATH]: REALIGN });
    expect(
      await screen.findByText(
        /資産 顧客調整ドラフト Agent（架空）: 追加（再利用の承認待ち）/,
      ),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        /資産 ナレッジ移転テンプレート（架空）: 追加（再利用できる）/,
      ),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        /資産 Wiki 整理 Agent（架空）: 追加（再利用の可否が未確認）/,
      ),
    ).toBeInTheDocument();
    expect(screen.getByText(/見直し 0 → 12/)).toBeInTheDocument();
  });

  it("names no asset that may not be reused, and gives no verdict, score or ranking", async () => {
    await openCompare({ [DIFF_PATH]: REALIGN });
    await screen.findByText(/実行可否/);
    const text = document.body.textContent ?? "";
    expect(text).not.toContain("asset-restricted-proposal");
    expect(text).not.toContain("顧客X向け提案書");
    expect(text).not.toMatch(
      /優れ|劣っ|勝ち|負け|おすすめ|推奨|スコア|順位|ランキング|★/,
    );
    expect(
      screen.getByText(/どちらが良いかは判断しません/),
    ).toBeInTheDocument();
  });

  it("shows a safe message when the role is refused", async () => {
    await openCompare({
      [DIFF_PATH]: new Response(
        JSON.stringify({ error: { code: "TSTE_FORBIDDEN" } }),
        { status: 403 },
      ),
    });
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "このロールには、この操作は許可されていません。",
    );
  });

  it("can be closed again", async () => {
    await openCompare();
    await screen.findByText(/実行可否/);
    fireEvent.click(screen.getByRole("button", { name: "能力の違いを閉じる" }));
    expect(screen.queryByText(/実行可否/)).toBeNull();
  });
});

describe("ReplanDiffSection — the same purpose before and after", () => {
  function runs(sameShape = true) {
    const base = cloneRun();
    base.runId = "run-base";
    const after = cloneRun();
    after.runId = "run-after";
    if (!sameShape) {
      after.run.scenarios = after.run.scenarios.map((s) => ({
        ...s,
        purposes: ["opportunity"],
      }));
    }
    return { base, after };
  }

  async function open(sameShape = true) {
    const { base, after } = runs(sameShape);
    const fetchMock = mockFetch(
      routes({ "/api/tste/scenarios/run-base": base }),
    );
    renderWithClient(<ReplanDiffSection after={after} baseRunId="run-base" />);
    fireEvent.click(
      await screen.findByRole("button", { name: "変更前後の違いを表示" }),
    );
    return { fetchMock, base, after };
  }

  it("asks for nothing until it is opened, then pairs scenarios of the same purpose", async () => {
    const { base, after } = runs();
    const fetchMock = mockFetch(
      routes({ "/api/tste/scenarios/run-base": base }),
    );
    renderWithClient(<ReplanDiffSection after={after} baseRunId="run-base" />);
    const button = await screen.findByRole("button", {
      name: "変更前後の違いを表示",
    });
    expect(
      asked(fetchMock).filter(
        (u) => u.includes("run-base") || u.includes("diff"),
      ),
    ).toEqual([]);
    fireEvent.click(button);
    await waitFor(() =>
      expect(asked(fetchMock).filter((u) => u.includes("diff")).length).toBe(
        base.run.scenarios.length,
      ),
    );
    for (const url of asked(fetchMock).filter((u) => u.includes("diff"))) {
      const q = new URL(url, "http://localhost").searchParams;
      expect(q.get("fromRunId")).toBe("run-base");
      expect(q.get("toRunId")).toBe("run-after");
      expect(q.get("fromScenarioId")).toBe(q.get("toScenarioId"));
    }
    expect((await screen.findAllByText(/（変更前 → 変更後）/)).length).toBe(
      base.run.scenarios.length,
    );
  });

  it("lists the scenarios that could not be matched, on both sides", async () => {
    const { base, after } = runs();
    after.run.scenarios = after.run.scenarios.map((s, i) =>
      i === 0 ? { ...s, purposes: ["opportunity" as const] } : s,
    );
    mockFetch(routes({ "/api/tste/scenarios/run-base": base }));
    renderWithClient(<ReplanDiffSection after={after} baseRunId="run-base" />);
    fireEvent.click(
      await screen.findByRole("button", { name: "変更前後の違いを表示" }),
    );
    const note = await screen.findByText(/突き合わせられなかった案/);
    expect(note).toHaveTextContent("変更前だけにある案: Delivery + Growth");
    expect(note).toHaveTextContent("変更後だけにある案: Opportunity");
    expect(await screen.findAllByText(/（変更前 → 変更後）/)).toHaveLength(
      base.run.scenarios.length - 1,
    );
  });

  it("says so when no purpose is shared before and after", async () => {
    await open(false);
    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent(
        "共通する目的の案がないため、突き合わせられません",
      ),
    );
  });

  it("shows nothing when the feature is off", async () => {
    const { base, after } = runs();
    mockFetch(routes({ "/api/tste/scenarios/run-base": base }, false));
    renderWithClient(
      <ReplanDiffSection after={after as StoredRun} baseRunId="run-base" />,
    );
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(screen.queryByText(/変更前後/)).toBeNull();
  });
});
