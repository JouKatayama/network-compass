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
  FeedbackEntry,
  FeedbackLabel,
  ItemKind,
  OnboardingPlan,
  ProjectList,
  RecommendationList,
} from "../lib/api/tci";
import brief01 from "./fixtures/tci-brief-01.json";
import onboarding03 from "./fixtures/tci-onboarding-03.json";
import projects01 from "./fixtures/tci-projects-01.json";
import recs03 from "./fixtures/tci-recs-03.json";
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
const FEEDBACK_PATH = "/api/tci/projects/project-demo-a/feedback";
const SETTINGS_PATH = "/api/tci/me/settings";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
});

/** A small stand-in for the server: what was said and what was chosen are kept between calls. */
function server(
  start: { given?: FeedbackEntry[]; kinds?: ItemKind[] } = {},
  fail: { feedback?: boolean; settings?: boolean } = {},
) {
  const state = {
    entries: [...(start.given ?? [])],
    kinds: [...(start.kinds ?? (["knowledge", "work"] as ItemKind[]))],
  };
  const feedbackRoutes = Object.fromEntries(
    RECS.items.map((item) => [
      `/api/tci/recommendations/${item.recommendationId}/feedback`,
      (init?: RequestInit) => {
        if (fail.feedback) return new Response("{}", { status: 500 });
        if (init?.method === "DELETE") {
          state.entries = state.entries.filter(
            (e) => e.recommendationId !== item.recommendationId,
          );
          return new Response(null, { status: 204 });
        }
        const { label } = JSON.parse(String(init?.body)) as {
          label: FeedbackLabel;
        };
        state.entries = [
          ...state.entries.filter(
            (e) => e.recommendationId !== item.recommendationId,
          ),
          { label, recommendationId: item.recommendationId },
        ];
        return { label, recommendationId: item.recommendationId };
      },
    ]),
  );
  const routes = {
    "/api/tci/features": { tci: true },
    "/api/tci/me/feedback": () => {
      if (fail.feedback) return new Response("{}", { status: 500 });
      state.entries = [];
      return new Response(null, { status: 204 });
    },
    "/api/tci/me/projects": PROJECTS,
    "/api/tci/projects/project-demo-a/brief": BRIEF,
    "/api/tci/projects/project-demo-a/onboarding": ONBOARDING,
    "/api/tci/projects/project-demo-a/recommendations": () => {
      const wrong = new Set(
        state.entries
          .filter((e) => e.label === "wrong_info")
          .map((e) => e.recommendationId),
      );
      const ofKind = RECS.items.filter((i) => state.kinds.includes(i.itemKind));
      return {
        ...RECS,
        hidden: ofKind.filter((i) => wrong.has(i.recommendationId)),
        items: ofKind.filter((i) => !wrong.has(i.recommendationId)),
      };
    },
    [FEEDBACK_PATH]: () => ({
      dataClass: "synthetic",
      entries: state.entries,
      projectId: "project-demo-a",
    }),
    [SETTINGS_PATH]: (init?: RequestInit) => {
      if (init?.method !== "PUT") return { shownKinds: state.kinds };
      if (fail.settings) return new Response("{}", { status: 500 });
      state.kinds = (
        JSON.parse(String(init.body)) as { shownKinds: ItemKind[] }
      ).shownKinds;
      return { shownKinds: state.kinds };
    },
    ...feedbackRoutes,
  };
  return { routes, state };
}

async function open(
  start: Parameters<typeof server>[0] = {},
  fail: Parameters<typeof server>[1] = {},
) {
  const world = server(start, fail);
  const fetchMock = mockFetch(world.routes);
  renderWithClient(<TciWorkspace />);
  await screen.findAllByTestId("tci-recommendation");
  return { ...world, fetchMock };
}

const cards = () => screen.getAllByTestId("tci-recommendation");
const buttonIn = (card: HTMLElement, name: string) =>
  within(card).getByRole("button", { name });
const puts = (fetchMock: ReturnType<typeof mockFetch>) =>
  fetchMock.mock.calls.filter(([, init]) => init?.method === "PUT");

describe("TciWorkspace — feedback on what was shown", () => {
  it("offers the three reactions on every recommendation, none chosen at first", async () => {
    await open();
    for (const card of cards()) {
      const group = within(card).getByRole("group");
      expect(within(group).getAllByRole("button")).toHaveLength(3);
      for (const name of ["役に立った", "不要", "誤情報"])
        expect(buttonIn(card, name)).toHaveAttribute("aria-pressed", "false");
    }
  });

  it("saves the reaction for that recommendation and shows it as chosen", async () => {
    const { fetchMock, state } = await open();
    const first = cards()[0] as HTMLElement;
    fireEvent.click(buttonIn(first, "役に立った"));
    await waitFor(() =>
      expect(buttonIn(cards()[0] as HTMLElement, "役に立った")).toHaveAttribute(
        "aria-pressed",
        "true",
      ),
    );
    const [url, init] = puts(fetchMock)[0] as unknown as [string, RequestInit];
    expect(url).toBe(
      `/api/tci/recommendations/${RECS.items[0]?.recommendationId}/feedback`,
    );
    expect(JSON.parse(String(init.body))).toEqual({ label: "useful" });
    expect(init.headers).toMatchObject({
      "X-TCI-Actor": "member-demo-01",
      "X-TCI-Role": "member",
    });
    expect(state.entries).toHaveLength(1);
    for (const other of cards().slice(1))
      expect(buttonIn(other, "役に立った")).toHaveAttribute(
        "aria-pressed",
        "false",
      );
  });

  it("replaces an earlier reaction instead of adding a second", async () => {
    const { state } = await open();
    fireEvent.click(buttonIn(cards()[0] as HTMLElement, "役に立った"));
    await waitFor(() =>
      expect(buttonIn(cards()[0] as HTMLElement, "役に立った")).toHaveAttribute(
        "aria-pressed",
        "true",
      ),
    );
    fireEvent.click(buttonIn(cards()[0] as HTMLElement, "不要"));
    await waitFor(() =>
      expect(buttonIn(cards()[0] as HTMLElement, "不要")).toHaveAttribute(
        "aria-pressed",
        "true",
      ),
    );
    expect(buttonIn(cards()[0] as HTMLElement, "役に立った")).toHaveAttribute(
      "aria-pressed",
      "false",
    );
    expect(state.entries).toHaveLength(1);
  });

  it("shows what the member said earlier when the page opens", async () => {
    const id = RECS.items[1]?.recommendationId ?? "";
    await open({ given: [{ label: "not_needed", recommendationId: id }] });
    expect(buttonIn(cards()[1] as HTMLElement, "不要")).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(buttonIn(cards()[0] as HTMLElement, "不要")).toHaveAttribute(
      "aria-pressed",
      "false",
    );
  });

  it("says it is kept for the member alone, is not about a person, and what a wrong-information reaction does", async () => {
    await open();
    expect(
      screen.getByText(/あなただけに保存します.*人の評価や配置には使いません/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        /「誤情報」を付けた資料は、あなたの一覧から隠れます.*ほかの人の一覧は変わらず.*いつでも戻せます.*ほかの反応では、表示は変わりません/,
      ),
    ).toBeInTheDocument();
  });

  it("does not change what is listed when a reaction other than wrong information is given", async () => {
    await open();
    const titles = () => cards().map((c) => c.querySelector("h4")?.textContent);
    const before = titles();
    fireEvent.click(buttonIn(cards()[0] as HTMLElement, "不要"));
    await waitFor(() =>
      expect(buttonIn(cards()[0] as HTMLElement, "不要")).toHaveAttribute(
        "aria-pressed",
        "true",
      ),
    );
    expect(titles()).toEqual(before);
    expect(titles()).toEqual(
      RECS.items.map((i) => `${i.itemLabel} ${i.title}`),
    );
  });

  it("shows a safe message when the reaction cannot be saved", async () => {
    await open({}, { feedback: true });
    fireEvent.click(buttonIn(cards()[0] as HTMLElement, "役に立った"));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "反応を保存できませんでした。",
    );
    expect(buttonIn(cards()[0] as HTMLElement, "役に立った")).toHaveAttribute(
      "aria-pressed",
      "false",
    );
  });
});

describe("TciWorkspace — a wrong-information reaction sets the item aside", () => {
  const titles = () => cards().map((c) => c.querySelector("h4")?.textContent);

  it("takes that card out of the list at once, says so, and keeps it under 'hidden'", async () => {
    await open();
    const first = RECS.items[0];
    const total = cards().length;
    fireEvent.click(buttonIn(cards()[0] as HTMLElement, "誤情報"));
    await waitFor(() => expect(cards().length).toBe(total - 1));
    expect(titles().join()).not.toContain(first?.title ?? "?");
    expect(screen.getByRole("status")).toHaveTextContent(
      `「${first?.title}」を、あなたの一覧から隠しました`,
    );
    expect(screen.getByText("隠した資料（1 件）")).toBeInTheDocument();
    expect(screen.getAllByTestId("tci-hidden")[0]).toHaveTextContent(
      first?.title ?? "?",
    );
  });

  it("shows no 'hidden' section when nothing is set aside", async () => {
    await open();
    expect(screen.queryByText(/隠した資料（\d+ 件）/)).toBeNull();
    expect(screen.queryAllByTestId("tci-hidden")).toHaveLength(0);
  });

  it("brings the item back to the list with one button, which takes the reaction back", async () => {
    const id = RECS.items[0]?.recommendationId ?? "";
    const { fetchMock, state } = await open({
      given: [{ label: "wrong_info", recommendationId: id }],
    });
    expect(cards().length).toBe(RECS.items.length - 1);
    fireEvent.click(
      screen.getByRole("button", {
        name: `「${RECS.items[0]?.title}」を一覧に戻す`,
      }),
    );
    await waitFor(() => expect(cards().length).toBe(RECS.items.length));
    expect(state.entries).toEqual([]);
    const deletes = fetchMock.mock.calls.filter(
      ([, init]) => init?.method === "DELETE",
    );
    expect(deletes.map(([url]) => String(url))).toEqual([
      `/api/tci/recommendations/${id}/feedback`,
    ]);
    expect(screen.queryByText(/隠した資料（\d+ 件）/)).toBeNull();
  });

  it("brings it back, too, when another reaction replaces the wrong-information one", async () => {
    const id = RECS.items[0]?.recommendationId ?? "";
    await open({ given: [{ label: "wrong_info", recommendationId: id }] });
    fireEvent.click(
      screen.getByRole("button", {
        name: `「${RECS.items[0]?.title}」を一覧に戻す`,
      }),
    );
    await waitFor(() => expect(cards().length).toBe(RECS.items.length));
  });

  it("shows a safe message when the item cannot be brought back", async () => {
    const id = RECS.items[0]?.recommendationId ?? "";
    await open(
      { given: [{ label: "wrong_info", recommendationId: id }] },
      { feedback: true },
    );
    fireEvent.click(
      screen.getByRole("button", {
        name: `「${RECS.items[0]?.title}」を一覧に戻す`,
      }),
    );
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "表示に戻せませんでした。",
    );
    expect(cards().length).toBe(RECS.items.length - 1);
  });

  it("sets aside only the one item and leaves the others as they were", async () => {
    await open();
    const before = titles();
    fireEvent.click(buttonIn(cards()[1] as HTMLElement, "誤情報"));
    await waitFor(() => expect(cards().length).toBe(before.length - 1));
    expect(titles()).toEqual(before.filter((_, i) => i !== 1));
  });
});
describe("TciWorkspace — taking every reaction back, and how long they are kept", () => {
  const clear = () =>
    screen.getByRole("button", { name: "自分の反応をすべて消す" });

  it("says how long reactions are kept, that the period is provisional, and that the member can clear them", async () => {
    await open();
    expect(
      screen.getByText(
        /最後に更新してから 90 日を過ぎたものを、運用者が消します（期間は仮置きです）。自分で消すこともできます/,
      ),
    ).toBeInTheDocument();
  });

  it("asks before it deletes, and nothing is sent until the member agrees", async () => {
    const id = RECS.items[0]?.recommendationId ?? "";
    const { fetchMock, state } = await open({
      given: [{ label: "useful", recommendationId: id }],
    });
    fireEvent.click(clear());
    expect(
      screen.getByText(/これまでの反応をすべて消します/),
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "やめる" }));
    expect(clear()).toBeInTheDocument();
    expect(state.entries).toHaveLength(1);
    expect(
      fetchMock.mock.calls.filter(([, init]) => init?.method === "DELETE"),
    ).toHaveLength(0);
  });

  it("deletes everything on agreement, brings hidden items back and confirms it", async () => {
    const first = RECS.items[0]?.recommendationId ?? "";
    const second = RECS.items[1]?.recommendationId ?? "";
    const { fetchMock, state } = await open({
      given: [
        { label: "wrong_info", recommendationId: first },
        { label: "useful", recommendationId: second },
      ],
    });
    expect(cards().length).toBe(RECS.items.length - 1);
    fireEvent.click(clear());
    fireEvent.click(screen.getByRole("button", { name: "消す" }));
    await waitFor(() => expect(cards().length).toBe(RECS.items.length));
    expect(state.entries).toEqual([]);
    expect(await screen.findByRole("status")).toHaveTextContent(
      "これまでの反応を、すべて消しました。",
    );
    const deletes = fetchMock.mock.calls.filter(
      ([, init]) => init?.method === "DELETE",
    );
    expect(deletes.map(([url]) => String(url))).toEqual([
      "/api/tci/me/feedback",
    ]);
    for (const card of cards())
      for (const name of ["役に立った", "不要", "誤情報"])
        expect(buttonIn(card, name)).toHaveAttribute("aria-pressed", "false");
  });

  it("drops the earlier 'set aside' notice once everything is erased", async () => {
    await open();
    const first = RECS.items[0];
    fireEvent.click(buttonIn(cards()[0] as HTMLElement, "誤情報"));
    expect(await screen.findByRole("status")).toHaveTextContent(
      `「${first?.title}」を、あなたの一覧から隠しました`,
    );
    fireEvent.click(clear());
    fireEvent.click(screen.getByRole("button", { name: "消す" }));
    await waitFor(() => expect(cards().length).toBe(RECS.items.length));
    const status = await screen.findByRole("status");
    expect(status).toHaveTextContent("これまでの反応を、すべて消しました。");
    expect(screen.queryByText(/あなたの一覧から隠しました/)).toBeNull();
  });

  it("shows a safe message and keeps the reactions when it cannot delete", async () => {
    const id = RECS.items[0]?.recommendationId ?? "";
    const { state } = await open(
      { given: [{ label: "useful", recommendationId: id }] },
      { feedback: true },
    );
    fireEvent.click(clear());
    fireEvent.click(screen.getByRole("button", { name: "消す" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "反応を消せませんでした。",
    );
    expect(state.entries).toHaveLength(1);
  });
});

describe("TciWorkspace — which kinds the list shows", () => {
  const box = (name: string) => screen.findByRole("checkbox", { name });

  it("starts with every kind chosen and says it applies to the member's own list", async () => {
    await open();
    expect(await box("資料・テンプレート")).toBeChecked();
    expect(await box("参画時の必読資料")).toBeChecked();
    expect(
      screen.getByText(
        /あなたの一覧にだけ効きます.*ほかの人の一覧は変わりません/,
      ),
    ).toBeInTheDocument();
  });

  it("is honest that nothing is notified", async () => {
    await open();
    await box("資料・テンプレート");
    expect(
      screen.getByText(/通知は送りません（通知の仕組みは、まだありません）/),
    ).toBeInTheDocument();
  });

  it("saves the choice and the list follows it", async () => {
    const { fetchMock, state } = await open();
    const before = cards().length;
    fireEvent.click(await box("参画時の必読資料"));
    await waitFor(() => expect(state.kinds).toEqual(["knowledge"]));
    const [url, init] = puts(fetchMock).find(([u]) =>
      String(u).endsWith("/me/settings"),
    ) as unknown as [string, RequestInit];
    expect(url).toBe(SETTINGS_PATH);
    expect(JSON.parse(String(init.body))).toEqual({
      shownKinds: ["knowledge"],
    });
    await waitFor(() => expect(cards().length).toBeLessThan(before));
    for (const card of cards())
      expect(card).not.toHaveTextContent("参画したばかり");
    expect(await box("参画時の必読資料")).not.toBeChecked();
    expect(await box("資料・テンプレート")).toBeChecked();
  });

  it("can be undone", async () => {
    const { state } = await open({ kinds: ["knowledge"] });
    fireEvent.click(await box("参画時の必読資料"));
    await waitFor(() => expect(state.kinds).toEqual(["knowledge", "work"]));
    await waitFor(() => expect(cards().length).toBe(RECS.items.length));
  });

  it("can choose nothing and then shows that there is nothing to show", async () => {
    const { state } = await open({ kinds: ["work"] });
    fireEvent.click(await box("参画時の必読資料"));
    await waitFor(() => expect(state.kinds).toEqual([]));
    expect(
      await screen.findByText("いま、出せる資料はありません。"),
    ).toBeInTheDocument();
  });

  it("shows a safe message when the choice cannot be saved", async () => {
    await open({}, { settings: true });
    fireEvent.click(await box("資料・テンプレート"));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "保存できませんでした。",
    );
  });
});

describe("TciWorkspace — what these controls never say", () => {
  it("uses no score, rank, popularity or compatibility words", async () => {
    await open();
    await screen.findByRole("checkbox", { name: "資料・テンプレート" });
    expect(document.body.textContent ?? "").not.toMatch(
      /スコア|ランキング|順位|人気|相性|成功確率|★|おすすめ度/,
    );
  });
});
