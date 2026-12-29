import {
  cleanup,
  fireEvent,
  screen,
  waitFor,
  within,
} from "@testing-library/react";

import { OnboardingPanel } from "../features/tci/onboarding-panel";
import type {
  OnboardingItem,
  OnboardingPhaseId,
  OnboardingPlan,
} from "../lib/api/tci";
import onboarding03 from "./fixtures/tci-onboarding-03.json";
import { mockFetch, renderWithClient } from "./tste-helpers";

const BASE = onboarding03 as unknown as OnboardingPlan;
const PATH = "/api/tci/projects/project-demo-a/onboarding";
const MAX_OWN = 10;

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
});

interface Own {
  itemId: string;
  phase: OnboardingPhaseId;
  text: string;
}

/** A small stand-in for the server: ticks and own items are kept between calls. */
function server() {
  const state = { own: [] as Own[], ticks: new Set<string>() };
  const plan = (): OnboardingPlan => {
    const next = structuredClone(BASE);
    for (const phase of next.phases) {
      phase.items = phase.items.map((i) => ({
        ...i,
        done: state.ticks.has(i.itemId),
      }));
      for (const o of state.own.filter((x) => x.phase === phase.phase)) {
        phase.items.push({
          detail: null,
          done: state.ticks.has(o.itemId),
          evidence: [],
          itemId: o.itemId,
          label: o.text,
          origin: "own",
        } satisfies OnboardingItem);
      }
    }
    next.ownItemsLeft = MAX_OWN - state.own.length;
    return next;
  };
  return { plan, state };
}

describe("OnboardingPanel", () => {
  it("shows the four periods in order, marks today in words and carries the private note", async () => {
    mockFetch({ [PATH]: BASE });
    renderWithClient(<OnboardingPanel projectId="project-demo-a" />);
    expect(
      await screen.findByRole("heading", { level: 2, name: /最初の 30 日/ }),
    ).toHaveTextContent("参画 8 日目");
    const phases = screen.getAllByTestId("tci-onb-phase");
    expect(
      phases.map((p) =>
        p.querySelector("h3")?.textContent?.replace("いま", ""),
      ),
    ).toEqual(["1〜3 日目", "4〜7 日目", "8〜14 日目", "15〜30 日目"]);
    const now = phases.filter((p) => p.textContent?.includes("いま"));
    expect(now).toHaveLength(1);
    expect(now[0]).toHaveTextContent("8〜14 日目");
    expect(screen.getByTestId("tci-onb-private")).toHaveTextContent(
      "PL・管理者を含め、ほかの人には見えず",
    );
    expect(phases[3]).toHaveTextContent("この期間の項目は、あなたが決めます");
  });

  it("gives every project item its source and lists nothing without one", async () => {
    mockFetch({ [PATH]: BASE });
    renderWithClient(<OnboardingPanel projectId="project-demo-a" />);
    const items = await screen.findAllByTestId("tci-onb-item");
    expect(items).toHaveLength(7);
    for (const item of items) expect(item).toHaveTextContent("出典:");
    expect(screen.queryByText(/旧手順書/)).toBeNull();
  });

  it("counts in words and shows no percentage, bar or score", async () => {
    mockFetch({ [PATH]: BASE });
    const { container } = renderWithClient(
      <OnboardingPanel projectId="project-demo-a" />,
    );
    expect(await screen.findByTestId("tci-onb-count")).toHaveTextContent(
      "チェック済み 0 / 7",
    );
    expect(container.textContent).not.toMatch(/%|％|スコア|順位|達成率/);
    expect(
      container.querySelector("progress, [role='progressbar'], meter"),
    ).toBeNull();
  });

  it("saves a tick for the member and shows the new count", async () => {
    const srv = server();
    const fetchMock = mockFetch({
      [PATH]: () => srv.plan(),
      "*items/goal": (init?: RequestInit) => {
        const { done } = JSON.parse(String(init?.body)) as { done: boolean };
        if (done) srv.state.ticks.add("goal");
        else srv.state.ticks.delete("goal");
        return srv.plan();
      },
    });
    renderWithClient(<OnboardingPanel projectId="project-demo-a" />);
    const box = await screen.findByRole("checkbox", {
      name: /案件の目的を読む/,
    });
    fireEvent.click(box);
    await waitFor(() =>
      expect(screen.getByTestId("tci-onb-count")).toHaveTextContent(
        "チェック済み 1 / 7",
      ),
    );
    const put = fetchMock.mock.calls.find(
      ([url]) => String(url) === `${PATH}/items/goal`,
    );
    const init = put?.[1] as RequestInit;
    expect(init.method).toBe("PUT");
    expect(JSON.parse(String(init.body))).toEqual({ done: true });
    expect(init.headers).toMatchObject({ "X-TCI-Role": "member" });
    expect(
      screen.getByRole("checkbox", { name: /案件の目的を読む/ }),
    ).toBeChecked();
  });

  it("adds an item of the member's own with an id chosen here, and takes it back", async () => {
    const srv = server();
    const fetchMock = mockFetch({
      [PATH]: () => srv.plan(),
      [`${PATH}/own-items/`]: (init?: RequestInit) => init,
    });
    const inner = fetchMock.getMockImplementation()!;
    fetchMock.mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.includes("/own-items/")) {
        if (init?.method === "PUT") {
          const body = JSON.parse(String(init.body)) as Omit<Own, "itemId">;
          srv.state.own = [{ itemId: url.split("/").pop()!, ...body }];
          return new Response(JSON.stringify(srv.plan()), {
            headers: { "content-type": "application/json" },
            status: 200,
          });
        }
        srv.state.own = [];
        return new Response(null, { status: 204 });
      }
      return inner(input, init);
    });
    renderWithClient(<OnboardingPanel projectId="project-demo-a" />);
    await screen.findByTestId("tci-onboarding");
    fireEvent.change(screen.getByLabelText("自分の項目"), {
      target: { value: "  先輩に質問する時間を取る  " },
    });
    fireEvent.click(screen.getByRole("button", { name: "足す" }));
    const added = await screen.findByText("先輩に質問する時間を取る");
    expect(added.closest("li")).toHaveTextContent("自分の項目");
    const put = fetchMock.mock.calls.find(([, init]) => init?.method === "PUT");
    expect(String(put?.[0])).toMatch(
      new RegExp(`^${PATH}/own-items/own-[0-9a-f]{16}$`),
    );
    expect(JSON.parse(String((put?.[1] as RequestInit).body))).toEqual({
      phase: "days_4_7",
      text: "先輩に質問する時間を取る",
    });
    expect(screen.getByLabelText("自分の項目")).toHaveValue("");
    fireEvent.click(
      screen.getByRole("button", {
        name: "自分の項目「先輩に質問する時間を取る」を消す",
      }),
    );
    await waitFor(() =>
      expect(screen.queryByText("先輩に質問する時間を取る")).toBeNull(),
    );
  });

  it("does not send an empty item", async () => {
    const fetchMock = mockFetch({ [PATH]: BASE });
    renderWithClient(<OnboardingPanel projectId="project-demo-a" />);
    await screen.findByTestId("tci-onboarding");
    const add = screen.getByRole("button", { name: "足す" });
    expect(add).toBeDisabled();
    fireEvent.change(screen.getByLabelText("自分の項目"), {
      target: { value: "   " },
    });
    expect(add).toBeDisabled();
    expect(fetchMock.mock.calls.some(([, i]) => i?.method === "PUT")).toBe(
      false,
    );
  });

  it("stops offering to add once the limit is reached", async () => {
    mockFetch({ [PATH]: { ...BASE, ownItemsLeft: 0 } });
    renderWithClient(<OnboardingPanel projectId="project-demo-a" />);
    await screen.findByTestId("tci-onboarding");
    fireEvent.change(screen.getByLabelText("自分の項目"), {
      target: { value: "もう一つ" },
    });
    expect(screen.getByRole("button", { name: "足す" })).toBeDisabled();
    expect(screen.getByText(/これ以上は足せません/)).toBeVisible();
  });

  it("asks before it resets, and does nothing when the member backs out", async () => {
    const fetchMock = mockFetch({
      [PATH]: (init?: RequestInit) =>
        init?.method === "DELETE" ? new Response(null, { status: 204 }) : BASE,
    });
    renderWithClient(<OnboardingPanel projectId="project-demo-a" />);
    await screen.findByTestId("tci-onboarding");
    fireEvent.click(screen.getByRole("button", { name: "最初からやり直す" }));
    const confirm = screen.getByRole("group", { name: "やり直しの確認" });
    expect(confirm).toHaveTextContent("すべて消します");
    expect(fetchMock.mock.calls.some(([, i]) => i?.method === "DELETE")).toBe(
      false,
    );
    fireEvent.click(within(confirm).getByRole("button", { name: "やめる" }));
    expect(screen.queryByRole("group", { name: "やり直しの確認" })).toBeNull();
    expect(fetchMock.mock.calls.some(([, i]) => i?.method === "DELETE")).toBe(
      false,
    );
    fireEvent.click(screen.getByRole("button", { name: "最初からやり直す" }));
    fireEvent.click(
      within(screen.getByRole("group", { name: "やり直しの確認" })).getByRole(
        "button",
        { name: "消す" },
      ),
    );
    await waitFor(() =>
      expect(fetchMock.mock.calls.some(([, i]) => i?.method === "DELETE")).toBe(
        true,
      ),
    );
  });

  it("says plainly when the first thirty days are over and marks no period as now", async () => {
    mockFetch({
      [PATH]: {
        ...BASE,
        dayNumber: 170,
        phases: BASE.phases.map((p) => ({ ...p, current: false })),
        withinWindow: false,
      },
    });
    renderWithClient(<OnboardingPanel projectId="project-demo-a" />);
    expect(await screen.findByTestId("tci-onb-after")).toHaveTextContent(
      "30 日を過ぎています",
    );
    expect(screen.queryByText("いま")).toBeNull();
  });

  it("says so when the join date has not come yet", async () => {
    mockFetch({
      [PATH]: {
        ...BASE,
        dayNumber: null,
        phases: BASE.phases.map((p) => ({ ...p, current: false })),
        withinWindow: false,
      },
    });
    renderWithClient(<OnboardingPanel projectId="project-demo-a" />);
    expect(
      await screen.findByRole("heading", { level: 2, name: /最初の 30 日/ }),
    ).toHaveTextContent("参画日は、これからです");
    expect(screen.queryByTestId("tci-onb-after")).toBeNull();
  });

  it("shows a safe message and a retry when the plan cannot be read", async () => {
    mockFetch({ [PATH]: new Response("{}", { status: 404 }) });
    renderWithClient(<OnboardingPanel projectId="project-demo-a" />);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "見つかりませんでした。",
    );
    expect(screen.getByRole("button", { name: "再試行" })).toBeVisible();
  });

  it("shows the limit message when the server refuses another item", async () => {
    mockFetch({
      [PATH]: BASE,
      [`${PATH}/own-items/`]: new Response(
        JSON.stringify({ error: { code: "TCI_ONBOARDING_LIMIT" } }),
        { headers: { "content-type": "application/json" }, status: 409 },
      ),
    });
    renderWithClient(<OnboardingPanel projectId="project-demo-a" />);
    await screen.findByTestId("tci-onboarding");
    fireEvent.change(screen.getByLabelText("自分の項目"), {
      target: { value: "足したい" },
    });
    fireEvent.click(screen.getByRole("button", { name: "足す" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("10 個まで");
    expect(screen.getByLabelText("自分の項目")).toHaveValue("足したい");
  });
});
