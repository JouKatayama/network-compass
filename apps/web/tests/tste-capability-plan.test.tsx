import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { CapabilityPlanSection } from "../features/tste/capability-plan-panel";
import type { ComplementPlan, StoredRun } from "../lib/api/tste";
import planBalanced from "./fixtures/tste-plan-balanced.json";
import planRealign from "./fixtures/tste-plan-realign.json";
import realignRun from "./fixtures/tste-run-realign.json";
import { mockFetch, renderWithClient } from "./tste-helpers";

const BALANCED = planBalanced as unknown as ComplementPlan;
const REALIGN = planRealign as unknown as ComplementPlan;
const RUN = realignRun as unknown as StoredRun;
const PLAN_PATH = `/api/tste/scenarios/${RUN.runId}/capability-graph/complements`;

afterEach(() => {
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
});

function routes(
  plan: unknown = REALIGN,
  on = true,
  extra: Record<string, unknown> = {},
) {
  return {
    "/api/tste/features": { capabilityGraph: on },
    [PLAN_PATH]: plan,
    ...extra,
  };
}

const asked = (fetchMock: ReturnType<typeof mockFetch>) =>
  fetchMock.mock.calls.map(([url]) => String(url));

function section(scenarioId = REALIGN.scenarioId) {
  return (
    <CapabilityPlanSection
      runId={RUN.runId}
      scenarioId={scenarioId}
      scenarios={RUN.run.scenarios}
    />
  );
}

async function openPlan(plan: unknown = REALIGN, extra = {}) {
  const fetchMock = mockFetch(routes(plan, true, extra));
  renderWithClient(section());
  fireEvent.click(
    await screen.findByRole("button", { name: "補完の計画を表示" }),
  );
  return fetchMock;
}

const gaps = async () => screen.findAllByTestId("plan-gap");

describe("CapabilityPlanSection — only when it can be useful", () => {
  it("shows nothing and asks for nothing when the feature is off", async () => {
    const fetchMock = mockFetch(routes(REALIGN, false));
    renderWithClient(section());
    await waitFor(() =>
      expect(asked(fetchMock)).toContain("/api/tste/features"),
    );
    await new Promise((resolve) => setTimeout(resolve, 30));
    expect(screen.queryByText(/補完の計画/)).toBeNull();
    expect(asked(fetchMock).filter((u) => u.includes("complements"))).toEqual(
      [],
    );
  });

  it("shows nothing while the feature check is still pending", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => new Promise<Response>(() => undefined)),
    );
    renderWithClient(section());
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(screen.queryByText(/補完の計画/)).toBeNull();
  });

  it("asks nothing until the person opens it, then asks for this scenario", async () => {
    const fetchMock = mockFetch(routes());
    renderWithClient(section());
    const open = await screen.findByRole("button", {
      name: "補完の計画を表示",
    });
    expect(open).toHaveAttribute("aria-expanded", "false");
    expect(asked(fetchMock).filter((u) => u.includes("complements"))).toEqual(
      [],
    );
    fireEvent.click(open);
    await gaps();
    const url = new URL(
      asked(fetchMock).find((u) => u.includes("complements")) ?? "",
      "http://localhost",
    );
    expect(url.pathname).toBe(PLAN_PATH);
    expect(Object.fromEntries(url.searchParams)).toEqual({
      scenarioId: REALIGN.scenarioId,
    });
    expect(
      screen.getByRole("button", { name: "補完の計画を閉じる" }),
    ).toHaveAttribute("aria-expanded", "true");
  });
});

describe("CapabilityPlanSection — what it says", () => {
  it("names each gap with its role, skill and state, and counts them", async () => {
    await openPlan();
    const [customer] = await gaps();
    expect(customer).toHaveTextContent("顧客調整");
    expect(customer).toHaveTextContent("ROL-CUSTCOORD");
    expect(customer).toHaveTextContent("未確認");
    expect(customer).toHaveTextContent("必要な水準 L3（必須）");
    expect(screen.getByRole("status")).toHaveTextContent(
      `足りない・確認が要るスキル ${REALIGN.gaps.length} 件`,
    );
  });

  it("separates what this scenario holds from what other scenarios hold, naming them", async () => {
    await openPlan();
    const [customer] = await gaps();
    const here = within(customer as HTMLElement).getByText("この案にある補完")
      .nextElementSibling as HTMLElement;
    expect(here).toHaveTextContent("顧客調整ドラフト Agent（架空）");
    expect(here).toHaveTextContent("レビューの追加");
    const elsewhere = within(customer as HTMLElement).getByText(
      "ほかの案にある補完",
    ).nextElementSibling as HTMLElement;
    expect(elsewhere).toHaveTextContent("副担当");
    expect(elsewhere).toHaveTextContent("Resilienceの案");
    expect(elsewhere).not.toHaveTextContent("顧客調整ドラフト Agent");
  });

  it("says that using another scenario's complement means choosing it or replanning", async () => {
    await openPlan();
    const [customer] = await gaps();
    expect(customer).toHaveTextContent(
      "その案を選ぶか、条件を変えて再計画します。この案の判定は変わりません。",
    );
  });

  it("shows each complement in exactly the state it is in, and none as settled", async () => {
    await openPlan();
    const [customer] = await gaps();
    expect(customer).toHaveTextContent("再利用の承認待ち（承認前は使えない）");
    expect(customer).toHaveTextContent("提案（チームの合意が必要）");
    expect(customer).toHaveTextContent(
      "本人の合意は未取得（確定扱いにしない）",
    );
    expect(customer).not.toHaveTextContent("承諾済み");
    expect(customer).not.toHaveTextContent("再利用できる");
  });

  it("shows a usable asset as usable and a pending one as unconfirmed", async () => {
    await openPlan();
    const all = await gaps();
    const knowledge = all[1] as HTMLElement;
    expect(knowledge).toHaveTextContent("再利用できる");
    expect(knowledge).toHaveTextContent(
      "再利用の可否が未確認（確認前は使えない）",
    );
  });

  it("never shows an unanswered support request as accepted", async () => {
    const plan = structuredClone(BALANCED);
    const first = plan.gaps[0];
    if (!first) throw new Error("fixture has no gap");
    first.here = [
      {
        hoursPerWeek: 4,
        kind: "support",
        label: "Aさん（架空）の支援",
        ref: "offer-x",
        status: "pending",
      },
    ];
    await openPlan(plan);
    const [gap] = await gaps();
    expect(gap).toHaveTextContent("承諾待ち（確定扱いにしない）");
    expect(gap).toHaveTextContent("週 4 時間");
    expect(gap).not.toHaveTextContent("承諾済み");
  });

  it("says plainly when nothing can cover a gap anywhere", async () => {
    const plan = structuredClone(BALANCED);
    for (const gap of plan.gaps) {
      gap.here = [];
      gap.elsewhere = [];
    }
    plan.gapsWithoutAnyComplement = plan.gaps.length;
    await openPlan(plan);
    const [gap] = await gaps();
    expect(gap).toHaveTextContent("この案には、補完の材料がありません。");
    expect(gap).toHaveTextContent("ほかの案にも、補完の材料がありません。");
    expect(screen.getByRole("status")).toHaveTextContent(
      `どの案にも補完の材料がないもの ${plan.gaps.length} 件`,
    );
  });

  it("says so when the scenario has nothing missing", async () => {
    const plan = structuredClone(BALANCED);
    plan.gaps = [];
    plan.gapsWithoutAnyComplement = 0;
    await openPlan(plan);
    expect(
      await screen.findByText(
        "この案には、足りない・確認が要るスキルはありません。",
      ),
    ).toBeInTheDocument();
    expect(screen.queryByTestId("plan-gap")).toBeNull();
  });

  it("carries the warnings and the versions it was built from", async () => {
    await openPlan();
    await gaps();
    for (const warning of REALIGN.warnings)
      expect(screen.getByText(warning)).toBeInTheDocument();
    expect(
      screen.getByText(new RegExp(`計画 ${REALIGN.planVersion}`)),
    ).toHaveTextContent(REALIGN.snapshotHash.slice(0, 12));
  });

  it("uses no score, rank, best-choice or compatibility words", async () => {
    await openPlan();
    await gaps();
    expect(document.body.textContent ?? "").not.toMatch(
      /スコア|ランキング|順位|相性|成功確率|★|おすすめ|最適|最良|優先度/,
    );
  });
});

describe("CapabilityPlanSection — errors", () => {
  it("shows a safe message when the role is refused", async () => {
    await openPlan(
      new Response(JSON.stringify({ error: { code: "TSTE_FORBIDDEN" } }), {
        status: 403,
      }),
    );
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "このロールには、この操作は許可されていません。",
    );
  });

  it("shows a safe message when the plan cannot be loaded", async () => {
    await openPlan(new Response("{}", { status: 500 }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "補完の計画を表示できませんでした。",
    );
  });
});

describe("CapabilityPlanSection — the summary (UI-15)", () => {
  const gap = REALIGN.gaps[0]!;
  const pending = {
    hoursPerWeek: 2,
    kind: "support" as const,
    label: "Aさんのレビュー",
    ref: "req-pending",
    status: "pending",
  };
  const accepted = {
    hoursPerWeek: 3,
    kind: "support" as const,
    label: "Bさんのレビュー",
    ref: "req-accepted",
    status: "accepted",
  };
  const backup = {
    hoursPerWeek: null,
    kind: "backup" as const,
    label: "メンバーC",
    ref: "p-c",
    status: "proposed",
  };
  const SUMMARY_PLAN: ComplementPlan = {
    ...REALIGN,
    gaps: [
      { ...gap, here: [pending, backup], severity: "hard", skillId: "s-1" },
      {
        ...gap,
        here: [pending, accepted, { ...pending, ref: "req-pending-2" }],
        severity: "soft",
        skillId: "s-2",
      },
    ],
  };

  it("counts required and reference conditions, and each complement once by kind and state", async () => {
    await openPlan(SUMMARY_PLAN);
    const summary = await screen.findByTestId("plan-summary");
    expect(summary).toHaveTextContent("必須の条件 1 件・参考の条件 1 件");
    const rows = within(summary)
      .getAllByRole("row")
      .slice(1)
      .map((r) => r.textContent);
    expect(rows).toEqual([
      "支援承諾待ち（確定扱いにしない）2",
      "副担当本人の合意は未取得（確定扱いにしない）1",
      "支援承諾済み1",
    ]);
  });

  it("keeps accepted and pending support hours apart, counting a shared request once", async () => {
    await openPlan(SUMMARY_PLAN);
    expect(await screen.findByTestId("plan-support-hours")).toHaveTextContent(
      "承諾済み 週 3 時間・承諾待ち 週 4 時間",
    );
  });

  it("shows no rate or percentage", async () => {
    await openPlan(SUMMARY_PLAN);
    await screen.findByTestId("plan-summary");
    expect(document.body.textContent).not.toMatch(/%|進捗|解消率/);
  });

  it("has no summary when nothing is missing", async () => {
    await openPlan({ ...REALIGN, gaps: [], gapsWithoutAnyComplement: 0 });
    await screen.findByText(/足りない・確認が要るスキルはありません/);
    expect(screen.queryByTestId("plan-summary")).toBeNull();
  });
});
