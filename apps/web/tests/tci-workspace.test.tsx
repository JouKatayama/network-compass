import {
  cleanup,
  fireEvent,
  screen,
  waitFor,
  within,
} from "@testing-library/react";

import { TciWorkspace } from "../features/tci/tci-workspace";
import type {
  BriefView,
  Explanation,
  OnboardingPlan,
  ProjectList,
  RecommendationList,
} from "../lib/api/tci";
import brief01 from "./fixtures/tci-brief-01.json";
import onboarding03 from "./fixtures/tci-onboarding-03.json";
import projects01 from "./fixtures/tci-projects-01.json";
import recs03 from "./fixtures/tci-recs-03.json";
import why03 from "./fixtures/tci-why-03.json";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/tci",
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

const PROJECTS = projects01 as unknown as ProjectList;
const BRIEF = brief01 as unknown as BriefView;
const ONBOARDING = onboarding03 as unknown as OnboardingPlan;
const RECS = recs03 as unknown as RecommendationList;
const WHY = why03 as unknown as Explanation;

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
});

function routes(extra: Record<string, unknown> = {}, on = true) {
  return {
    "/api/tci/features": { tci: on },
    "/api/tci/me/projects": PROJECTS,
    "/api/tci/projects/project-demo-a/brief": BRIEF,
    "/api/tci/projects/project-demo-a/onboarding": ONBOARDING,
    "/api/tci/projects/project-demo-a/recommendations": RECS,
    "/api/tci/projects/project-demo-a/feedback": {
      dataClass: "synthetic",
      entries: [],
      projectId: "project-demo-a",
    },
    "/api/tci/me/settings": { shownKinds: ["knowledge", "work"] },
    [`/api/tci/recommendations/${WHY.recommendation.recommendationId}/explanation`]:
      WHY,
    ...extra,
  };
}

const asked = (fetchMock: ReturnType<typeof mockFetch>) =>
  fetchMock.mock.calls.map(([url]) => String(url));

async function open(extra: Record<string, unknown> = {}) {
  const fetchMock = mockFetch(routes(extra));
  renderWithClient(<TciWorkspace />);
  await screen.findAllByTestId("tci-block");
  return fetchMock;
}

describe("TciWorkspace — only when it is turned on", () => {
  it("says so and asks for nothing when the feature is off", async () => {
    const fetchMock = mockFetch(routes({}, false));
    renderWithClient(<TciWorkspace />);
    expect(
      await screen.findByText(/まだ有効になっていません/),
    ).toBeInTheDocument();
    expect(asked(fetchMock).filter((u) => u.includes("/api/tci/me"))).toEqual(
      [],
    );
    expect(screen.queryByTestId("tci-block")).toBeNull();
  });

  it("always shows that this is synthetic data in shadow mode", async () => {
    await open();
    expect(screen.getByText("Shadow Mode")).toBeInTheDocument();
    expect(screen.getByText("合成データ")).toBeInTheDocument();
    expect(screen.getByText(/これは架空データです/)).toBeInTheDocument();
  });
});

describe("TciWorkspace — the catch-up", () => {
  it("shows the five blocks in order, with the project name", async () => {
    await open();
    const blocks = await screen.findAllByTestId("tci-block");
    expect(
      blocks.map((b) => within(b).getByRole("heading").textContent),
    ).toEqual([
      "● 目的・背景",
      "○ あなたの担当",
      "◆ 決まっていること",
      "▲ 必読資料",
      "■ レビューの方法",
    ]);
    expect(
      screen.getByRole("heading", { name: /AI 設計プロジェクト（架空）/ }),
    ).toBeInTheDocument();
  });

  it("gives every statement its source, version and date", async () => {
    await open();
    const decisions = (
      await screen.findAllByTestId("tci-block")
    )[2] as HTMLElement;
    expect(decisions).toHaveTextContent("設計レビューは、毎週水曜に行う。");
    expect(decisions).toHaveTextContent(
      "出典: 決定記録: レビューの曜日（架空）・版 1・更新 2026-11-10",
    );
  });

  it("says 情報未確認 for a block that has nothing, and writes nothing in its place", async () => {
    const empty = structuredClone(BRIEF);
    const block = empty.blocks[2];
    if (!block) throw new Error("fixture has no block");
    block.items = [];
    block.unknown = true;
    block.note = "情報未確認（出典のある決定がありません）";
    await open({ "/api/tci/projects/project-demo-a/brief": empty });
    const decisions = (
      await screen.findAllByTestId("tci-block")
    )[2] as HTMLElement;
    expect(decisions).toHaveTextContent(
      "情報未確認（出典のある決定がありません）",
    );
    expect(decisions.querySelector("li")).toBeNull();
  });

  it("says for each block how many statements have a source, or that it is not confirmed", async () => {
    const mixed = structuredClone(BRIEF);
    const emptied = mixed.blocks[2];
    if (!emptied) throw new Error("fixture has no block");
    emptied.items = [];
    emptied.unknown = true;
    emptied.note = "情報未確認（出典のある決定がありません）";
    await open({ "/api/tci/projects/project-demo-a/brief": mixed });
    const blocks = await screen.findAllByTestId("tci-block");
    const status = (block: HTMLElement) =>
      within(block).getByTestId("tci-block-status").textContent;
    blocks.forEach((block, index) => {
      const source = mixed.blocks[index];
      expect(status(block)).toBe(
        source && source.items.length > 0
          ? `出典あり ${source.items.length} 件`
          : "情報未確認",
      );
    });
    expect(status(blocks[2] as HTMLElement)).toBe("情報未確認");
    expect(status(blocks[0] as HTMLElement)).toMatch(/^出典あり \d+ 件$/);
  });

  it("keeps the status outside the heading, so the heading is still just the block's name", async () => {
    await open();
    const [first] = await screen.findAllByTestId("tci-block");
    expect(within(first as HTMLElement).getByRole("heading").textContent).toBe(
      "● 目的・背景",
    );
  });

  it("puts the source under each statement, readable as its own line", async () => {
    await open();
    const decisions = (
      await screen.findAllByTestId("tci-block")
    )[2] as HTMLElement;
    const source = decisions.querySelector("li .tci-source");
    expect(source?.textContent).toBe(
      "出典: 決定記録: レビューの曜日（架空）・版 1・更新 2026-11-10",
    );
  });

  it("says that the page shows the project's history and documents, not an assessment of people", async () => {
    await open();
    expect(screen.getByTestId("tci-scope-note")).toHaveTextContent(
      "人についての評価や比較は出しません",
    );
  });

  it("never names another project or something hidden", async () => {
    await open();
    await screen.findAllByTestId("tci-block");
    const text = document.body.textContent ?? "";
    for (const word of [
      "別案件",
      "顧客X向け提案書",
      "設計ドラフト Agent",
      "旧設計ガイド",
    ])
      expect(text).not.toContain(word);
  });
});

describe("TciWorkspace — recommendations and their reasons", () => {
  it("shows a new joiner the must-read first and the reason for each", async () => {
    await open();
    const cards = await screen.findAllByTestId("tci-recommendation");
    expect(cards).toHaveLength(RECS.items.length);
    expect(cards[0]).toHaveTextContent("必読資料");
    expect(cards[0]).toHaveTextContent("参画したばかり");
    expect(cards[0]).toHaveTextContent("案件に新しく参画したため");
  });

  it("calls reuse approved only where it is, and never says an asset was merely found", async () => {
    await open();
    const cards = await screen.findAllByTestId("tci-recommendation");
    const knowledge = cards[1] as HTMLElement;
    expect(knowledge).toHaveTextContent("再利用が承認済みの資料です。");
    expect(cards[0]).not.toHaveTextContent("再利用が承認済み");
    expect(
      screen.getByText(/見つかったことは、承認の代わりになりません/),
    ).toBeInTheDocument();
  });

  it("explains why only when asked, and says what, why, to whom, when and on which source", async () => {
    const fetchMock = await open();
    const cards = await screen.findAllByTestId("tci-recommendation");
    const card = cards[1] as HTMLElement;
    expect(asked(fetchMock).filter((u) => u.includes("explanation"))).toEqual(
      [],
    );
    const button = within(card).getByRole("button", {
      name: "なぜこれが出ていますか",
    });
    expect(button).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(button);
    const why = await within(card).findByTestId("tci-why");
    for (const head of [
      "何が:",
      "なぜ:",
      "誰に:",
      "いつ:",
      "どの情報に基づいて:",
    ])
      expect(why).toHaveTextContent(head);
    expect(
      within(card).getByRole("button", { name: "理由を閉じる" }),
    ).toHaveAttribute("aria-expanded", "true");
  });

  it("says when there is nothing to offer", async () => {
    await open({
      "/api/tci/projects/project-demo-a/recommendations": {
        ...RECS,
        items: [],
      },
    });
    expect(
      await screen.findByText("いま、出せる資料はありません。"),
    ).toBeInTheDocument();
  });

  it("admits when there are more candidates than are shown", async () => {
    await open({
      "/api/tci/projects/project-demo-a/recommendations": {
        ...RECS,
        hasMore: true,
      },
    });
    expect(await screen.findByText(/表示は 5 件までです/)).toBeInTheDocument();
  });

  it("uses no score, rank, popularity or compatibility words", async () => {
    await open();
    await screen.findAllByTestId("tci-recommendation");
    expect(document.body.textContent ?? "").not.toMatch(
      /スコア|ランキング|順位|相性|人気|成功確率|★|おすすめ度/,
    );
  });
});

describe("TciWorkspace — who is looking", () => {
  it("asks as the chosen demo member, and asks again when the member changes", async () => {
    const fetchMock = await open();
    const sent = () =>
      fetchMock.mock.calls
        .filter(([url]) => String(url).endsWith("/brief"))
        .map(
          ([, init]) =>
            (init?.headers as Record<string, string>)["X-TCI-Actor"],
        );
    expect(sent()).toEqual(["member-demo-01"]);
    fireEvent.change(screen.getByLabelText("表示する人"), {
      target: { value: "member-demo-03" },
    });
    await waitFor(() => expect(sent()).toContain("member-demo-03"));
    expect(
      fetchMock.mock.calls.every(
        ([, init]) =>
          !init?.headers ||
          (init.headers as Record<string, string>)["X-TCI-Role"] !== "admin",
      ),
    ).toBe(true);
  });

  it("says plainly when the member is in no project", async () => {
    mockFetch(
      routes({ "/api/tci/me/projects": { projects: [], disclaimer: "" } }),
    );
    renderWithClient(<TciWorkspace />);
    expect(
      await screen.findByText(
        "あなたが参加している案件は、見つかりませんでした。",
      ),
    ).toBeInTheDocument();
  });

  it("shows a safe message when the catch-up cannot be loaded", async () => {
    mockFetch(
      routes({
        "/api/tci/projects/project-demo-a/brief": new Response(
          JSON.stringify({ error: { code: "TCI_NOT_FOUND" } }),
          { status: 404 },
        ),
      }),
    );
    renderWithClient(<TciWorkspace />);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "見つかりませんでした。",
    );
  });

  it("shows a safe message when the identity is not configured", async () => {
    mockFetch(
      routes({
        "/api/tci/me/projects": new Response(
          JSON.stringify({ error: { code: "TCI_AUTH_NOT_CONFIGURED" } }),
          { status: 401 },
        ),
      }),
    );
    renderWithClient(<TciWorkspace />);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "本人確認がまだ設定されていない",
    );
  });
});
