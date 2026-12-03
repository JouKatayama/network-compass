import {
  cleanup,
  fireEvent,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { WorkHub } from "../features/home/work-hub";
import { NEXT_ACTION_DISMISSALS_KEY } from "../lib/next-action-dismissals";
import { brief, request } from "./work-hub-fixtures";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/",
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

beforeEach(() => {
  window.localStorage.clear();
  window.sessionStorage.clear();
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const ON = {
  "/api/dfi/features": { analytics: false, dfi: true },
  "/api/tci/features": { tci: true },
};
const OFF = {
  "/api/dfi/features": { analytics: false, dfi: false },
  "/api/tci/features": { tci: false },
};
const PROJECTS = {
  disclaimer: "x",
  projects: [{ name: "サンプル案件A", projectId: "project-a" }],
};
const TWO_PROJECTS = {
  disclaimer: "x",
  projects: [
    { name: "サンプル案件A", projectId: "project-a" },
    { name: "サンプル案件B", projectId: "project-b" },
  ],
};
const down = () => new Response("{}", { status: 500 });

const card = (id: string) => screen.getByTestId(id);
const settled = (id: string) =>
  waitFor(() =>
    expect(card(id).getAttribute("data-status")).not.toBe("loading"),
  );

const REQUESTS = {
  requests: [
    request("late", {
      canReview: true,
      dueAt: "2026-12-12T00:00:00Z",
      question: "設計方針を変えてよいか",
    }),
    request("soon", {
      dueAt: "2026-12-04T00:00:00Z",
      isMine: true,
      overdue: true,
      question: "追加の根拠を出す",
      status: "needs_information",
    }),
    request("elsewhere", {
      canReview: true,
      projectRef: "project-b",
      question: "別案件の判断",
    }),
  ],
};

describe("the work hub — when nothing is turned on", () => {
  it("says so on each card, asks for nothing, and still links to the network", async () => {
    const fetchMock = mockFetch(OFF);
    renderWithClient(<WorkHub />);
    await settled("hub-mission");
    expect(card("hub-mission")).toHaveAttribute("data-status", "disabled");
    expect(card("hub-context")).toHaveAttribute("data-status", "disabled");
    expect(card("hub-decision")).toHaveAttribute("data-status", "disabled");
    expect(card("hub-actions")).toHaveAttribute("data-status", "disabled");
    expect(card("hub-mission")).toHaveTextContent("有効になっていません");
    expect(card("hub-network")).toHaveAttribute("data-status", "ready");
    expect(
      within(card("hub-network")).getByRole("link", {
        name: /マイネットワーク/,
      }),
    ).toHaveAttribute("href", "/network");
    const asked = fetchMock.mock.calls.map(([url]) => String(url));
    expect(asked.some((u) => u.includes("/me/projects"))).toBe(false);
    expect(asked.some((u) => u.startsWith("/api/dfi/requests"))).toBe(false);
    expect(asked.some((u) => u.includes("/brief"))).toBe(false);
  });
});

describe("the work hub — with Team Context and Decision Flow on", () => {
  const routes = () => ({
    ...ON,
    "/api/dfi/requests": REQUESTS,
    "/api/tci/me/projects": PROJECTS,
    "/api/tci/projects/project-a/brief": brief("project-a"),
  });

  it("shows the mission with the source of each line, and the role", async () => {
    mockFetch(routes());
    renderWithClient(<WorkHub />);
    await waitFor(() =>
      expect(card("hub-mission")).toHaveAttribute("data-status", "ready"),
    );
    const mission = card("hub-mission");
    expect(mission).toHaveTextContent("サンプル案件A");
    expect(mission).toHaveTextContent("サンプル案件の目的を示す文");
    expect(mission).toHaveTextContent("出典: サンプル資料1・版 2");
    expect(mission).toHaveTextContent("設計担当: 設計案を作る");
  });

  it("lists what waits for the person: dated decisions first, then the reading, each with why", async () => {
    mockFetch(routes());
    renderWithClient(<WorkHub />);
    await waitFor(() =>
      expect(within(card("hub-actions")).getAllByRole("listitem")).toHaveLength(
        4,
      ),
    );
    const items = within(card("hub-actions")).getAllByRole("listitem");
    const labels = items.map((li) => li.querySelector("a")?.textContent);
    expect(labels).toEqual([
      "追加の根拠を出す",
      "設計方針を変えてよいか",
      "設計方針メモ",
      "レビュー運用メモ",
    ]);
    expect(items[0]).toHaveTextContent("期限超過");
    expect(items[0]).toHaveTextContent("追加の情報を求められています");
    expect(items[1]).toHaveTextContent("あなたのレビューを待っています");
    expect(items[2]).toHaveTextContent("案件の必読資料です");
    expect(items[2]).toHaveTextContent("出典: サンプル資料1・版 2");
    expect(
      within(items[0] as HTMLElement).getByRole("link", {
        name: "追加の根拠を出す",
      }),
    ).toHaveAttribute("href", "/dfi");
    expect(
      within(items[2] as HTMLElement).getByRole("link", {
        name: "設計方針メモ",
      }),
    ).toHaveAttribute("href", "/tci");
    // The request of the other project is not in this project's list.
    expect(card("hub-actions")).not.toHaveTextContent("別案件の判断");
  });

  it("counts for Decision Flow and says that a due date passing is not an approval", async () => {
    mockFetch(routes());
    renderWithClient(<WorkHub />);
    await waitFor(() =>
      expect(card("hub-decision")).toHaveAttribute("data-status", "ready"),
    );
    const counts = card("hub-decision");
    expect(
      within(counts).getByText("あなたのレビュー待ち").nextSibling,
    ).toHaveTextContent("1");
    expect(
      within(counts).getByText("あなたの依頼（進行中）").nextSibling,
    ).toHaveTextContent("1");
    expect(
      within(counts).getByText("期限超過", { selector: "dt" }).nextSibling,
    ).toHaveTextContent("1");
    expect(counts).toHaveTextContent(
      "期限を過ぎても、承認になるわけではありません。",
    );
    expect(
      within(counts).getByRole("link", { name: /判断・業務継続を開く/ }),
    ).toHaveAttribute("href", "/dfi");
  });

  it("counts the must-read items and the unconfirmed ones for Team Context", async () => {
    mockFetch({
      ...routes(),
      "/api/tci/projects/project-a/brief": brief("project-a", {
        decisions: { items: [], note: "情報未確認（出典なし）", unknown: true },
      }),
    });
    renderWithClient(<WorkHub />);
    await waitFor(() =>
      expect(card("hub-context")).toHaveAttribute("data-status", "ready"),
    );
    const context = card("hub-context");
    expect(within(context).getByText("必読資料").nextSibling).toHaveTextContent(
      "2",
    );
    expect(
      within(context).getByText("情報未確認の項目").nextSibling,
    ).toHaveTextContent("1");
  });

  it("writes 情報未確認 where a block is unknown, and never fills it in", async () => {
    mockFetch({
      ...routes(),
      "/api/tci/projects/project-a/brief": brief("project-a", {
        goal_and_context: {
          items: [],
          note: "情報未確認（出典のある目的がありません）",
          unknown: true,
        },
        my_assignments: { items: [], note: null, unknown: true },
        must_read: { items: [], note: null, unknown: true },
      }),
    });
    renderWithClient(<WorkHub />);
    await waitFor(() =>
      expect(card("hub-mission")).toHaveAttribute("data-status", "ready"),
    );
    expect(card("hub-mission")).toHaveTextContent(
      "情報未確認（出典のある目的がありません）",
    );
    expect(
      within(card("hub-mission")).getAllByText("情報未確認").length,
    ).toBeGreaterThan(0);
    expect(card("hub-mission")).not.toHaveTextContent(
      "サンプル案件の目的を示す文",
    );
    const labels = within(card("hub-actions"))
      .getAllByRole("listitem")
      .map((li) => li.querySelector("a")?.textContent);
    expect(labels).toEqual(["追加の根拠を出す", "設計方針を変えてよいか"]);
  });

  it("says there is no project yet, instead of a blank", async () => {
    mockFetch({
      ...routes(),
      "/api/tci/me/projects": { disclaimer: "x", projects: [] },
    });
    renderWithClient(<WorkHub />);
    await waitFor(() =>
      expect(card("hub-mission")).toHaveAttribute("data-status", "empty"),
    );
    expect(card("hub-mission")).toHaveTextContent(
      "参画中の案件が、まだありません",
    );
  });

  it("says nothing waits when nothing does", async () => {
    mockFetch({
      ...routes(),
      "/api/dfi/requests": { requests: [] },
      "/api/tci/projects/project-a/brief": brief("project-a", {
        must_read: { items: [], note: null, unknown: true },
      }),
    });
    renderWithClient(<WorkHub />);
    await waitFor(() =>
      expect(card("hub-actions")).toHaveAttribute("data-status", "empty"),
    );
    expect(card("hub-actions")).toHaveTextContent(
      "対応を待っている項目はありません",
    );
  });

  it("changes the project and reads that project's brief and requests", async () => {
    const fetchMock = mockFetch({
      ...routes(),
      "/api/tci/me/projects": TWO_PROJECTS,
      "/api/tci/projects/project-b/brief": brief("project-b"),
    });
    renderWithClient(<WorkHub />);
    const select = await screen.findByRole("combobox", { name: "案件" });
    await waitFor(() =>
      expect(card("hub-mission")).toHaveTextContent("サンプル案件A"),
    );
    fireEvent.change(select, { target: { value: "project-b" } });
    await waitFor(() =>
      expect(card("hub-mission")).toHaveTextContent("サンプル案件B"),
    );
    expect(
      fetchMock.mock.calls.some(([url]) =>
        String(url).includes("/projects/project-b/brief"),
      ),
    ).toBe(true);
    await waitFor(() =>
      expect(card("hub-actions")).toHaveTextContent("別案件の判断"),
    );
    expect(card("hub-actions")).not.toHaveTextContent("追加の根拠を出す");
  });
});

describe("the work hub — one source failing does not take the others down", () => {
  it("shows an error and a retry only on Decision Flow when its requests fail, and the rest stay", async () => {
    let healthy = false;
    mockFetch({
      ...ON,
      "/api/dfi/requests": () => (healthy ? REQUESTS : down()),
      "/api/tci/me/projects": PROJECTS,
      "/api/tci/projects/project-a/brief": brief("project-a"),
    });
    renderWithClient(<WorkHub />);
    await waitFor(() =>
      expect(card("hub-decision")).toHaveAttribute("data-status", "error"),
    );
    expect(within(card("hub-decision")).getByRole("alert")).toHaveTextContent(
      "判断の依頼を読み込めませんでした",
    );
    await waitFor(() =>
      expect(card("hub-mission")).toHaveAttribute("data-status", "ready"),
    );
    expect(card("hub-context")).toHaveAttribute("data-status", "ready");
    // The reading still shows, with a note that the list may be incomplete.
    await waitFor(() =>
      expect(card("hub-actions")).toHaveTextContent("設計方針メモ"),
    );
    expect(within(card("hub-actions")).getByRole("alert")).toHaveTextContent(
      "一部の情報を読み込めませんでした",
    );

    healthy = true;
    fireEvent.click(
      within(card("hub-decision")).getByRole("button", {
        name: "もう一度読み込む",
      }),
    );
    await waitFor(() =>
      expect(card("hub-decision")).toHaveAttribute("data-status", "ready"),
    );
    expect(card("hub-actions")).toHaveTextContent("追加の根拠を出す");
    expect(within(card("hub-actions")).queryByRole("alert")).toBeNull();
  });

  it("shows an error and a retry on the mission when the brief fails, and Decision Flow stays", async () => {
    let healthy = false;
    mockFetch({
      ...ON,
      "/api/dfi/requests": REQUESTS,
      "/api/tci/me/projects": PROJECTS,
      "/api/tci/projects/project-a/brief": () =>
        healthy ? brief("project-a") : down(),
    });
    renderWithClient(<WorkHub />);
    await waitFor(() =>
      expect(card("hub-mission")).toHaveAttribute("data-status", "error"),
    );
    expect(card("hub-decision")).toHaveAttribute("data-status", "ready");
    expect(card("hub-actions")).toHaveTextContent("追加の根拠を出す");
    healthy = true;
    fireEvent.click(
      within(card("hub-mission")).getByRole("button", {
        name: "もう一度読み込む",
      }),
    );
    await waitFor(() =>
      expect(card("hub-mission")).toHaveAttribute("data-status", "ready"),
    );
    expect(card("hub-actions")).toHaveTextContent("設計方針メモ");
  });

  it("makes the next actions an error, not an empty list, when everything it reads failed", async () => {
    mockFetch({
      ...ON,
      "/api/dfi/requests": down(),
      "/api/tci/me/projects": down(),
    });
    renderWithClient(<WorkHub />);
    await waitFor(() =>
      expect(card("hub-actions")).toHaveAttribute("data-status", "error"),
    );
    expect(card("hub-actions")).not.toHaveTextContent(
      "対応を待っている項目はありません",
    );
  });
});

describe("the work hub — setting an action aside", () => {
  const routes = () => ({
    ...ON,
    "/api/dfi/requests": REQUESTS,
    "/api/tci/me/projects": PROJECTS,
    "/api/tci/projects/project-a/brief": brief("project-a"),
  });

  it("takes it off the list, remembers it in this browser only, and can bring it back", async () => {
    const fetchMock = mockFetch(routes());
    renderWithClient(<WorkHub />);
    const actions = () => card("hub-actions");
    await waitFor(() => expect(actions()).toHaveTextContent("設計方針メモ"));
    const before = fetchMock.mock.calls.length;

    fireEvent.click(
      within(actions()).getByRole("button", { name: "見送る: 設計方針メモ" }),
    );
    await waitFor(() =>
      expect(
        within(actions()).queryByRole("link", { name: "設計方針メモ" }),
      ).toBeNull(),
    );
    const stored = JSON.parse(
      window.localStorage.getItem(NEXT_ACTION_DISMISSALS_KEY) ?? "{}",
    );
    expect(Object.keys(stored)).toEqual([
      "reading:project-a:project-a-must_read-0",
    ]);
    expect(window.sessionStorage.length).toBe(0);
    // Nothing was sent anywhere for it.
    expect(
      fetchMock.mock.calls
        .slice(before)
        .filter(([, init]) => init?.method && init.method !== "GET"),
    ).toEqual([]);

    expect(actions()).toHaveTextContent("見送った項目（1）");
    fireEvent.click(
      within(actions()).getByRole("button", { name: "戻す: 設計方針メモ" }),
    );
    await waitFor(() =>
      expect(
        within(actions()).getByRole("link", { name: "設計方針メモ" }),
      ).toBeInTheDocument(),
    );
    expect(window.localStorage.getItem(NEXT_ACTION_DISMISSALS_KEY)).toBe("{}");
  });

  it("keeps an item set aside on the next visit, and does not touch the insight marks", async () => {
    window.localStorage.setItem(
      "nc_insight_dismissals",
      JSON.stringify({ keep: Date.now() }),
    );
    window.localStorage.setItem(
      NEXT_ACTION_DISMISSALS_KEY,
      JSON.stringify({ "decision:soon": Date.now() }),
    );
    mockFetch(routes());
    renderWithClient(<WorkHub />);
    await waitFor(() =>
      expect(card("hub-actions")).toHaveTextContent("設計方針を変えてよいか"),
    );
    expect(
      within(card("hub-actions")).queryByRole("link", {
        name: "追加の根拠を出す",
      }),
    ).toBeNull();
    expect(
      Object.keys(
        JSON.parse(
          window.localStorage.getItem("nc_insight_dismissals") ?? "{}",
        ),
      ),
    ).toEqual(["keep"]);
  });
});

describe("the work hub — what it must not show", () => {
  it("has no score, rank, fit or popularity wording, and no percentage bar, in any state", async () => {
    mockFetch({
      ...ON,
      "/api/dfi/requests": REQUESTS,
      "/api/tci/me/projects": PROJECTS,
      "/api/tci/projects/project-a/brief": brief("project-a"),
    });
    const { container } = renderWithClient(<WorkHub />);
    await waitFor(() =>
      expect(card("hub-actions")).toHaveAttribute("data-status", "ready"),
    );
    const text = container.textContent ?? "";
    for (const word of [
      "スコア",
      "順位",
      "ランク",
      "適合",
      "相性",
      "人気",
      "おすすめ度",
      "優先度",
      "%",
      "％",
    ]) {
      expect(text, word).not.toContain(word);
    }
    expect(
      container.querySelector('[role="progressbar"], progress, meter'),
    ).toBeNull();
  });
});

describe("the work hub — while some of it is still loading", () => {
  it("shows what has arrived, says more may come, and then adds the rest", async () => {
    let release: () => void = () => undefined;
    const gate = new Promise<void>((resolve) => {
      release = resolve;
    });
    const json = (body: unknown) =>
      new Response(JSON.stringify(body), {
        headers: { "content-type": "application/json" },
        status: 200,
      });
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/brief")) {
          await gate;
          return json(brief("project-a"));
        }
        if (url.startsWith("/api/tci/features")) return json({ tci: true });
        if (url.startsWith("/api/dfi/features")) {
          return json({ analytics: false, dfi: true });
        }
        if (url.includes("/me/projects")) return json(PROJECTS);
        if (url.startsWith("/api/dfi/requests")) return json(REQUESTS);
        return new Response("{}", { status: 404 });
      }),
    );
    renderWithClient(<WorkHub />);
    await waitFor(() =>
      expect(card("hub-actions")).toHaveTextContent("追加の根拠を出す"),
    );
    expect(card("hub-actions")).toHaveTextContent("ほかの情報を読み込み中です");
    expect(card("hub-actions")).not.toHaveTextContent("設計方針メモ");
    expect(card("hub-mission")).toHaveAttribute("data-status", "loading");
    release();
    await waitFor(() =>
      expect(card("hub-actions")).toHaveTextContent("設計方針メモ"),
    );
    expect(card("hub-actions")).not.toHaveTextContent(
      "ほかの情報を読み込み中です",
    );
  });
});
