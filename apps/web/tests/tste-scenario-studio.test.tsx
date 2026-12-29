import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { ScenarioStudio } from "../features/tste/scenario-studio";
import {
  cloneRun,
  mockFetch,
  renderWithClient,
  startExploring,
  studioRoutes,
} from "./tste-helpers";

const searchParams = vi.hoisted(() => ({ value: new URLSearchParams() }));
vi.mock("next/navigation", () => ({
  usePathname: () => "/tste/scenarios",
  useSearchParams: () => searchParams.value,
}));

async function openStudio(run = cloneRun()) {
  const fetchMock = mockFetch(studioRoutes(run));
  const view = renderWithClient(<ScenarioStudio />);
  await startExploring();
  await screen.findByRole("tab", { name: /Delivery \+ Growth/ });
  return { ...view, fetchMock };
}

async function openWithRun() {
  const run = cloneRun();
  mockFetch(studioRoutes(run));
  renderWithClient(<ScenarioStudio />);
  await startExploring();
  await screen.findByRole("tab", { name: /Delivery \+ Growth/ });
  return { run };
}

describe("ScenarioStudio", () => {
  it("makes no run just by opening the page, only when asked", async () => {
    const fetchMock = mockFetch(studioRoutes(cloneRun()));
    renderWithClient(<ScenarioStudio />);
    const start = await screen.findByRole("button", {
      name: "シナリオを探索する",
    });
    const posts = () =>
      fetchMock.mock.calls.filter(([, init]) => init?.method === "POST");
    expect(posts()).toHaveLength(0);
    expect(screen.queryAllByRole("tab")).toHaveLength(0);
    fireEvent.click(start);
    await screen.findByRole("tab", { name: /Delivery \+ Growth/ });
    expect(posts()).toHaveLength(1);
    expect(
      screen.queryByRole("button", { name: "シナリオを探索する" }),
    ).toBeNull();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    window.sessionStorage.clear();
    searchParams.value = new URLSearchParams();
  });

  it("shows the project context, shadow mode and fictitious-data badges", async () => {
    await openStudio();
    expect(
      screen.getByRole("heading", { name: "チーム設計シナリオ" }),
    ).toBeInTheDocument();
    expect(screen.getByText(/Shadow Mode/)).toBeInTheDocument();
    expect(screen.getByText("架空データ")).toBeInTheDocument();
    expect(screen.getByText("福祉AI導入PoV（架空）")).toBeInTheDocument();
    expect(
      screen.getByText("データ時点", { selector: "dt" }),
    ).toBeInTheDocument();
  });

  it("shows S1 to S6 in a fixed order, each with what this run did, and no winner", async () => {
    const run = cloneRun();
    run.run.unavailablePurposes = [
      {
        detail: "合成の理由",
        purpose: "resilience",
        reasonCode: "NO_CONSENTED_PREFERENCE",
        safeAlternatives: [],
      },
    ];
    await openStudio(run);
    const strip = screen.getByRole("region", {
      name: "設計シナリオ（S1〜S6）",
    });
    const items = within(strip).getAllByRole("listitem");
    expect(items.map((i) => i.querySelector("strong")?.textContent)).toEqual([
      "S1 Delivery",
      "S2 Balanced",
      "S3 Growth",
      "S4 Opportunity",
      "S5 Resilience",
      "S6 Re:Align（配置変更なし）",
    ]);
    expect(screen.getByTestId("tste-status-delivery")).toHaveTextContent(
      "この実行で作成",
    );
    expect(screen.getByTestId("tste-status-growth")).toHaveTextContent(
      "この実行で作成",
    );
    expect(screen.getByTestId("tste-status-resilience")).toHaveTextContent(
      "作れなかった",
    );
    expect(screen.getByTestId("tste-status-opportunity")).toHaveTextContent(
      "この実行の対象外",
    );
    expect(screen.getByTestId("tste-status-realign")).toHaveTextContent(
      "この実行の対象外",
    );
    expect(strip.textContent).not.toMatch(/推奨|おすすめ|最適|%|％/);
  });

  it("says that the plans are searched by fixed rules and that people decide, with the guardrails", async () => {
    await openStudio();
    const main = document.querySelector("main")?.textContent ?? "";
    expect(main).toContain("AI が配置を決めることはありません");
    const rails = screen.getByRole("region", { name: "守っていること" });
    expect(rails).toHaveTextContent("配置や人事を自動で決めない");
    expect(rails).toHaveTextContent("チーム設計の計算に使わない");
    expect(rails).toHaveTextContent("実配置への書き込みなし");
    expect(main).not.toMatch(/を推奨します|AIが複数案|実現可能性/);
  });

  it("merges purposes that chose the same team into one tab", async () => {
    await openStudio();
    const tabs = screen.getAllByRole("tab");
    expect(tabs.map((t) => t.textContent)).toEqual([
      expect.stringContaining("Delivery + Growth"),
      expect.stringContaining("Balanced"),
    ]);
    expect(
      screen.getByText(/同じ構成になったため、1つの案にまとめています/),
    ).toBeInTheDocument();
  });

  it("lists roles with pseudonymous assignees and Evidence status in the team table", async () => {
    await openStudio();
    const table = screen.getByRole("table", { name: /チーム構成/ });
    const aiRow = within(table).getByRole("row", { name: /AI設計/ });
    expect(within(aiRow).getByText("Cさん（架空）")).toBeInTheDocument();
    expect(
      within(aiRow).getByText("Stretch（レビュー付き）"),
    ).toBeInTheDocument();
    expect(
      within(aiRow).getAllByText(/未確認|水準未満|支援付き Stretch/).length,
    ).toBeGreaterThan(0);
  });

  it("shows an unaccepted Expert as pending, with a dashed relation and no confirmed hours", async () => {
    await openStudio();
    const support = screen.getByRole("region", {
      name: "支援関係（Expert / Mentor）",
    });
    expect(
      within(support).getByText(/承諾待ち（確定工数に含めない）/),
    ).toBeInTheDocument();
    expect(support.querySelector(".tste-support--pending")).not.toBeNull();
    expect(screen.getByText(/確定 0 \/ 承諾待ち 2/)).toBeInTheDocument();
  });

  it("never calls a not-fully-confirmed team executable", async () => {
    await openStudio();
    const status = screen.getByRole("status", { name: "" });
    expect(status).toHaveTextContent("承認待ち（実行不可）");
    expect(screen.queryByText(/実行可能（全条件が確認済み）/)).toBeNull();
  });

  it("explains open constraints with remedies", async () => {
    await openStudio();
    const panel = screen.getByRole("region", { name: "必須条件の判定" });
    expect(
      within(panel).getByText(/承認待ち: 顧客環境へのアクセス承認が必要/),
    ).toBeInTheDocument();
    expect(within(panel).getAllByText("対応案").length).toBeGreaterThan(0);
  });

  it("has no scores, stars, rankings, or placement-confirm control", async () => {
    const { container } = await openStudio();
    expect(container.textContent ?? "").not.toMatch(
      /★|☆|ランキング|順位|(?<!最)適性|成功確率/,
    );
    const buttonNames = screen
      .getAllByRole("button")
      .map((b) => b.textContent ?? "");
    expect(buttonNames.join("|")).not.toMatch(/確定する|配置確定|配置を確定/);
  });

  it("switches scenario and updates the team", async () => {
    await openStudio();
    fireEvent.click(screen.getByRole("tab", { name: /Balanced/ }));
    const table = screen.getByRole("table", { name: /チーム構成/ });
    const aiRow = within(table).getByRole("row", { name: /AI設計/ });
    expect(within(aiRow).getByText("Aさん（架空）")).toBeInTheDocument();
    expect(screen.queryByText(/承諾待ち（確定工数に含めない）/)).toBeNull();
    expect(
      screen.getByText("この案で想定する Expert の支援はありません。"),
    ).toBeInTheDocument();
  });

  it("compares two scenarios side by side and lets one be removed", async () => {
    await openStudio();
    expect(screen.getByText(/2案以上（最大3案）を選ぶ/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "この案を比較" }));
    fireEvent.click(screen.getByRole("tab", { name: /Balanced/ }));
    fireEvent.click(screen.getByRole("button", { name: "この案を比較" }));
    const compare = await screen.findByRole("region", {
      name: /案の比較（2 案）/,
    });
    expect(
      within(compare).getByRole("row", { name: /検証済みスキル充足率/ }),
    ).toBeInTheDocument();
    fireEvent.click(
      within(compare).getAllByRole("button", { name: "比較から外す" })[0]!,
    );
    expect(screen.getByText(/2案以上（最大3案）を選ぶ/)).toBeInTheDocument();
  });

  it("links hold and Decision Log to the decision workspace for this run and scenario", async () => {
    const { run } = await openWithRun();
    const hold = screen.getByRole("link", { name: "保留" });
    const log = screen.getByRole("link", { name: "Decision Log へ" });
    const holdUrl = new URL(hold.getAttribute("href") ?? "", "http://x");
    expect(holdUrl.pathname).toBe("/tste/decisions");
    expect(holdUrl.searchParams.get("run")).toBe(run.runId);
    expect(holdUrl.searchParams.get("kind")).toBe("hold");
    expect(holdUrl.searchParams.get("scenario")).toBe(
      run.run.scenarios[0]?.scenarioId,
    );
    expect(
      new URL(log.getAttribute("href") ?? "", "http://x").searchParams.get(
        "kind",
      ),
    ).toBeNull();
  });

  describe("sending support requests", () => {
    const requestRoutes = (sentList: unknown[] = []) => ({
      "*/support-requests": (init?: RequestInit) =>
        init?.method === "POST"
          ? {
              acceptanceStatus: "pending",
              expertPseudonym: "Aさん（架空）",
              hoursPerWeek: 2,
              offerId: "offer-a-ai-review",
              requestId: "req-1",
              roleId: "role-ai-design",
              roleTitle: "AI設計",
            }
          : { requests: sentList },
    });

    async function openWith(sentList: unknown[] = []) {
      const run = cloneRun();
      const fetchMock = mockFetch({
        ...studioRoutes(run),
        ...requestRoutes(sentList),
      });
      renderWithClient(<ScenarioStudio />);
      await startExploring();
      await screen.findByRole("tab", { name: /Delivery \+ Growth/ });
      return fetchMock;
    }

    it("offers to send the drafted requests and sends exactly those", async () => {
      const fetchMock = await openWith();
      const button = await screen.findByRole("button", {
        name: "支援を依頼（1件）",
      });
      expect(button).toBeEnabled();
      fireEvent.click(button);
      await waitFor(() => {
        const call = fetchMock.mock.calls.find(
          ([url, init]) =>
            String(url).endsWith("/support-requests") &&
            init?.method === "POST",
        );
        expect(JSON.parse(String(call?.[1]?.body))).toEqual({
          hoursPerWeek: 2,
          neededBy: null,
          offerId: "offer-a-ai-review",
          purpose: null,
          roleId: "role-ai-design",
        });
      });
      expect(
        await screen.findByText(/1件の支援依頼を送りました/),
      ).toBeInTheDocument();
    });

    it("sends nothing while the requests already sent cannot be read", async () => {
      const fetchMock = mockFetch({
        ...studioRoutes(cloneRun()),
        "*/support-requests": (init?: RequestInit) =>
          init?.method === "POST"
            ? { requests: [] }
            : new Response("{}", { status: 500 }),
      });
      renderWithClient(<ScenarioStudio />);
      await startExploring();
      await screen.findByRole("tab", { name: /Delivery \+ Growth/ });
      expect(
        await screen.findByText(
          /重複を避けるため、読み込めるまで依頼は送れません/,
        ),
      ).toBeInTheDocument();
      expect(
        screen.getByRole("button", { name: /^支援を依頼/ }),
      ).toBeDisabled();
      expect(
        fetchMock.mock.calls.some(
          ([url, init]) =>
            String(url).endsWith("/support-requests") &&
            init?.method === "POST",
        ),
      ).toBe(false);
    });

    it("sends the drafts once even when the button is clicked twice at once", async () => {
      const fetchMock = await openWith();
      const button = await screen.findByRole("button", {
        name: "支援を依頼（1件）",
      });
      fireEvent.click(button);
      fireEvent.click(button);
      expect(
        await screen.findByText(/1件の支援依頼を送りました/),
      ).toBeInTheDocument();
      expect(
        fetchMock.mock.calls.filter(
          ([url, init]) =>
            String(url).endsWith("/support-requests") &&
            init?.method === "POST",
        ),
      ).toHaveLength(1);
    });

    it("sends the chosen purpose and date with the requests, and offers no free text", async () => {
      const fetchMock = await openWith();
      const fields = await screen.findByRole("group", {
        name: "支援の依頼に添えること（任意）",
      });
      expect(within(fields).queryByRole("textbox")).toBeNull();
      fireEvent.change(within(fields).getByLabelText("依頼の目的"), {
        target: { value: "design_advice" },
      });
      fireEvent.change(within(fields).getByLabelText("必要な日"), {
        target: { value: "2026-12-01" },
      });
      fireEvent.click(
        screen.getByRole("button", { name: "支援を依頼（1件）" }),
      );
      await waitFor(() => {
        const call = fetchMock.mock.calls.find(
          ([url, init]) =>
            String(url).endsWith("/support-requests") &&
            init?.method === "POST",
        );
        expect(JSON.parse(String(call?.[1]?.body))).toMatchObject({
          neededBy: "2026-12-01",
          purpose: "design_advice",
        });
      });
    });

    it("lets the sender take a request back, and not one that was declined or already withdrawn", async () => {
      const base = {
        createdAt: "2026-11-09T01:00:00Z",
        expertPseudonym: "Aさん（架空）",
        hoursPerWeek: 2,
        offerId: "offer-a-ai-review",
        roleId: "role-ai-design",
        roleTitle: "AI設計",
        sentByYou: true,
      };
      const fetchMock = await openWith([
        {
          ...base,
          acceptanceStatus: "pending",
          neededBy: "2026-12-01",
          purpose: "review",
          requestId: "req-open",
          revision: 2,
        },
        { ...base, acceptanceStatus: "declined", requestId: "req-declined" },
        {
          ...base,
          acceptanceStatus: "pending",
          requestId: "req-theirs",
          sentByYou: false,
        },
        {
          ...base,
          acceptanceStatus: "accepted",
          requestId: "req-gone",
          withdrawnAt: "2026-11-10T01:00:00Z",
        },
      ]);
      const panel = await screen.findByRole("region", {
        name: "送信済みの支援依頼",
      });
      const rows = within(panel).getAllByTestId("tste-sent-request");
      expect(rows[0]).toHaveTextContent("目的: レビュー・2026-12-01 までに");
      expect(rows[3]).toHaveTextContent("取り消し済み");
      expect(rows[3]).not.toHaveTextContent("承諾済み");
      expect(within(rows[1]!).queryByRole("button")).toBeNull();
      // Sent by someone else: not offered, rather than refused after the click (FR-TSTE-10.11).
      expect(within(rows[2]!).queryByRole("button")).toBeNull();
      expect(within(rows[3]!).queryByRole("button")).toBeNull();
      fireEvent.click(
        within(rows[0]!).getByRole("button", { name: "取り消す" }),
      );
      await waitFor(() => {
        const call = fetchMock.mock.calls.find(([url]) =>
          String(url).endsWith("/support-requests/req-open/withdraw"),
        );
        expect(call?.[1]?.method).toBe("POST");
        // The revision read goes along, so an answer that arrived since is not overwritten.
        expect(JSON.parse(String(call?.[1]?.body))).toEqual({
          expectedRevision: 2,
        });
      });
    });

    it("explains that nothing counts until the expert accepts", async () => {
      await openWith();
      const button = await screen.findByRole("button", { name: /支援を依頼/ });
      expect(button).toHaveAttribute(
        "title",
        expect.stringContaining("承諾されるまで確定した工数には数えません"),
      );
    });

    it("has nothing to send for a team that needs no support", async () => {
      await openWith();
      fireEvent.click(await screen.findByRole("tab", { name: /Balanced/ }));
      expect(screen.getByRole("button", { name: "支援を依頼" })).toBeDisabled();
    });

    it("does not offer to send what was already sent, and lists it with its status", async () => {
      await openWith([
        {
          acceptanceStatus: "pending",
          createdAt: "2026-11-09T01:00:00Z",
          expertPseudonym: "Aさん（架空）",
          hoursPerWeek: 2,
          offerId: "offer-a-ai-review",
          requestId: "req-1",
          roleId: "role-ai-design",
          roleTitle: "AI設計",
        },
      ]);
      const panel = await screen.findByRole("region", {
        name: "送信済みの支援依頼",
      });
      expect(panel).toHaveTextContent("Aさん（架空） → AI設計");
      expect(panel).toHaveTextContent("返事待ち");
      expect(screen.getByRole("button", { name: "支援を依頼" })).toBeDisabled();
    });

    it("offers to send again what was sent and then withdrawn", async () => {
      await openWith([
        {
          acceptanceStatus: "pending",
          createdAt: "2026-11-09T01:00:00Z",
          expertPseudonym: "Aさん（架空）",
          hoursPerWeek: 2,
          offerId: "offer-a-ai-review",
          requestId: "req-1",
          roleId: "role-ai-design",
          roleTitle: "AI設計",
          withdrawnAt: "2026-11-10T01:00:00Z",
        },
      ]);
      expect(
        await screen.findByRole("button", { name: "支援を依頼（1件）" }),
      ).toBeEnabled();
    });

    it.each(["tno_hr", "admin", "member"])(
      "is unavailable to the %s role",
      async (name) => {
        window.sessionStorage.setItem("tste-role", name);
        mockFetch({ ...studioRoutes(cloneRun()), ...requestRoutes() });
        renderWithClient(<ScenarioStudio />);
        expect(await screen.findByRole("note")).toHaveTextContent(
          "は、いまのロール",
        );
        expect(screen.queryByRole("tab")).toBeNull();
        expect(
          screen.getByRole("button", { name: /支援を依頼/ }),
        ).toBeDisabled();
      },
    );

    it("shows a safe message when the request cannot be sent", async () => {
      const run = cloneRun();
      mockFetch({
        ...studioRoutes(run),
        "*/support-requests": (init?: RequestInit) =>
          init?.method === "POST"
            ? new Response(
                JSON.stringify({
                  error: { code: "TSTE_INVALID_REQUEST", message: "internal" },
                }),
                {
                  status: 422,
                },
              )
            : { requests: [] },
      });
      renderWithClient(<ScenarioStudio />);
      await startExploring();
      fireEvent.click(
        await screen.findByRole("button", { name: "支援を依頼（1件）" }),
      );
      const alert = await screen.findByText("入力内容を確認してください。");
      expect(alert).not.toHaveTextContent("internal");
    });
  });

  it("recomputes with the entered seed", async () => {
    const { fetchMock } = await openStudio();
    fireEvent.change(screen.getByLabelText("seed"), { target: { value: "5" } });
    fireEvent.click(screen.getByRole("button", { name: "再計算" }));
    await waitFor(() => {
      const posts = fetchMock.mock.calls.filter(
        ([url, init]) =>
          String(url).endsWith("/scenarios") && init?.method === "POST",
      );
      expect(
        posts.map(([, init]) => JSON.parse(String(init?.body)).seed),
      ).toEqual([0, 5]);
    });
  });

  it("shows search scope and reproducibility information", async () => {
    const run = cloneRun();
    await openStudio(run);
    const panel = screen.getByRole("region", { name: "探索の範囲と再現性" });
    expect(
      within(panel).getByText(run.run.metadata.snapshotHash.slice(0, 12)),
    ).toBeInTheDocument();
    expect(
      within(panel).getByText(/範囲限定（最適性は保証されません）/),
    ).toBeInTheDocument();
  });

  it("shows the collaboration-only improvement plan for the current team", async () => {
    await openStudio();
    const panel = screen.getByRole("region", { name: /運営改善案/ });
    expect(within(panel).getByText("同期時間")).toBeInTheDocument();
    expect(
      within(panel).getAllByText(/人員は変更しません/).length,
    ).toBeGreaterThan(0);
  });

  it("explains purposes that could not be generated, with alternatives", async () => {
    const run = cloneRun();
    run.run.unavailablePurposes = [
      {
        purpose: "growth",
        reasonCode: "NO_CONSENTED_PREFERENCE",
        detail:
          "Stretch 希望を公開している人がいないため、希望を使わない中立案のみ作成しました",
        safeAlternatives: ["希望を使わない中立案で比較する"],
      },
    ];
    await openStudio(run);
    const panel = screen.getByRole("region", { name: "生成できなかった目的" });
    expect(
      within(panel).getByText(/本人が希望を公開していない/),
    ).toBeInTheDocument();
    expect(
      within(panel).getByText("希望を使わない中立案で比較する"),
    ).toBeInTheDocument();
  });

  it("marks interrupted searches as provisional", async () => {
    const run = cloneRun();
    run.run.scenarios.forEach((s) => (s.provisional = true));
    await openStudio(run);
    expect(
      screen.getByText(/暫定案: 探索が時間内に完了していません/),
    ).toBeInTheDocument();
  });

  it("explains a failed generation with the blocking role and safe alternatives", async () => {
    const run = cloneRun();
    run.run.scenarios = [];
    run.run.unavailablePurposes = [];
    run.run.failure = {
      blockingRoleIds: ["role-ai-design"],
      detail: "必須 Role に、必須条件を満たす候補がいません",
      reasonCode: "INFEASIBLE_HARD_CONSTRAINT",
      safeAlternatives: ["Role の稼働量や期間を見直す"],
    };
    mockFetch(studioRoutes(run));
    renderWithClient(<ScenarioStudio />);
    await startExploring();
    expect(
      await screen.findByText("案を生成できませんでした"),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/条件を満たす候補がいない Role: AI設計/),
    ).toBeInTheDocument();
    expect(screen.getByText("Role の稼働量や期間を見直す")).toBeInTheDocument();
    expect(screen.queryAllByRole("tab")).toHaveLength(0);
  });

  it("shows an error message when loading fails", async () => {
    mockFetch({
      "/api/people/me": new Response("{}", { status: 404 }),
      "/api/tste/datasets": new Response("{}", { status: 500 }),
    });
    renderWithClient(<ScenarioStudio />);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "読み込みに失敗しました",
    );
  });
});
