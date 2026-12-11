import {
  cleanup,
  fireEvent,
  screen,
  waitFor,
  within,
} from "@testing-library/react";

import { RecommendationStudio } from "../features/recommendations/recommendation-studio";
import { LIMIT_KEY } from "../lib/recommendation-limit";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/recommendations",
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.localStorage.clear();
});

const person = (id: string, name: string) => ({
  displayName: name,
  location: null,
  organizationId: "o1",
  organizationName: "サンプル組織",
  personId: id,
  role: "マネージャー",
  skillNames: ["Facilitation"],
});

const item = (
  id: string,
  name: string,
  category: string,
  reasonCode: string,
) => ({
  category,
  lastContactAt: category === "RECONNECT" ? "2026-03-01T00:00:00Z" : null,
  person: person(id, name),
  reasonCode,
  reasonText: `${name}を出した理由の説明です。`,
});

const MIXED = {
  items: [
    item("p1", "メンバーA", "RECONNECT", "STRONG_PAST_RELATIONSHIP"),
    item("p2", "メンバーB", "DISCOVER", "COMMON_COMMUNITY"),
    item("p3", "メンバーC", "RECONNECT", "BECOMING_DORMANT"),
  ],
};
const INVEST = {
  items: [item("p4", "メンバーD", "INVESTMENT", "INVESTMENT_POTENTIAL")],
};

function world(
  mixed: unknown = MIXED,
  investment: unknown = INVEST,
  tci = true,
) {
  return mockFetch({
    "/api/recommendations/feedback": () => ({
      feedbackId: "f1",
      feedbackType: "DISMISSED",
      occurredAt: "2026-12-04T00:00:00Z",
      subjectPersonId: "p1",
    }),
    "/api/recommendations/investment": investment,
    "/api/recommendations": mixed,
    "/api/tci/features": { tci },
    "/api/people/me": { displayName: "T", personId: "x" },
    "/api/skills": {
      skills: [
        { name: "Cloud Architecture", skillId: "s1" },
        { name: "Facilitation", skillId: "s2" },
      ],
    },
  });
}

const sections = () => screen.findAllByTestId("studio-section");
const urls = (m: ReturnType<typeof mockFetch>) =>
  m.mock.calls.map(([u]) => String(u));
const posted = (m: ReturnType<typeof mockFetch>) =>
  JSON.parse(
    String(
      (m.mock.calls.find(([, i]) => i?.method === "POST")![1] as RequestInit)
        .body,
    ),
  );

describe("Recommendations", () => {
  it("keeps each kind in its own section and never mixes them", async () => {
    world();
    renderWithClient(<RecommendationStudio />);
    const list = await sections();
    expect(list.map((s) => s.querySelector("h2")?.textContent)).toEqual([
      "つながりを取り戻す",
      "新しく出会う",
      "関係を築き始める",
    ]);
    await waitFor(() =>
      expect(within(list[0]!).getAllByTestId("studio-card")).toHaveLength(2),
    );
    expect(within(list[1]!).getAllByTestId("studio-card")).toHaveLength(1);
    expect(within(list[2]!).getAllByTestId("studio-card")).toHaveLength(1);
    expect(
      within(list[0]!).getByRole("button", { name: "メンバーAを見送りにする" }),
    ).toBeVisible();
    expect(
      within(list[0]!).queryByRole("button", {
        name: "メンバーBを見送りにする",
      }),
    ).toBeNull();
  });

  it("gives each card its reason in words and its basis, and shows no score, rank, priority or role", async () => {
    world();
    renderWithClient(<RecommendationStudio />);
    await screen.findAllByTestId("studio-card");
    expect(screen.getByText("メンバーAを出した理由の説明です。")).toBeVisible();
    expect(screen.getByText("過去に深く関わった")).toBeVisible();
    expect(screen.getByText("根拠: あなた自身の交流の記録")).toBeVisible();
    // The page may say there is no rank; what matters is that no card shows one.
    for (const card of screen.getAllByTestId("studio-card"))
      expect(card.textContent).not.toMatch(
        /%|％|スコア|順位|優先|推奨度|人気|マネージャー/,
      );
  });

  it("sets a person aside with a clear answer and says for how long", async () => {
    const fetchMock = world();
    renderWithClient(<RecommendationStudio />);
    fireEvent.click(
      await screen.findByRole("button", { name: "メンバーAを見送りにする" }),
    );
    const note = await screen.findByRole("status");
    expect(note).toHaveTextContent("メンバーAさんを、一覧から外しました。");
    expect(note).toHaveTextContent("28");
    expect(posted(fetchMock)).toMatchObject({
      category: "RECONNECT",
      feedbackType: "DISMISSED",
      reasonCode: "STRONG_PAST_RELATIONSHIP",
      subjectPersonId: "p1",
    });
  });

  it.each([
    ["あとで", "SNOOZED", "60"],
    ["不要", "NOT_RELEVANT", "90"],
  ])("offers %s as %s (%s days)", async (label, type, days) => {
    const fetchMock = world();
    renderWithClient(<RecommendationStudio />);
    fireEvent.click(
      await screen.findByRole("button", { name: `メンバーBを${label}にする` }),
    );
    expect(await screen.findByRole("status")).toHaveTextContent(days);
    expect(posted(fetchMock).feedbackType).toBe(type);
  });

  it("also lets a person in the investment section be set aside", async () => {
    const fetchMock = world();
    renderWithClient(<RecommendationStudio />);
    fireEvent.click(
      await screen.findByRole("button", { name: "メンバーDを不要にする" }),
    );
    await screen.findByRole("status");
    expect(posted(fetchMock)).toMatchObject({
      category: "INVESTMENT",
      reasonCode: "INVESTMENT_POTENTIAL",
    });
  });

  it("asks for three per kind until the member chooses, and then for what they chose", async () => {
    const fetchMock = world();
    renderWithClient(<RecommendationStudio />);
    await screen.findAllByTestId("studio-card");
    expect(urls(fetchMock)).toEqual(
      expect.arrayContaining([
        "/api/recommendations?limit=3",
        "/api/recommendations/investment?limit=3",
      ]),
    );
    fireEvent.change(screen.getByLabelText("表示件数（種類ごと）"), {
      target: { value: "5" },
    });
    await waitFor(() =>
      expect(urls(fetchMock)).toContain("/api/recommendations?limit=5"),
    );
    expect(urls(fetchMock)).toContain(
      "/api/recommendations/investment?limit=5",
    );
    expect(window.localStorage.getItem(LIMIT_KEY)).toBe("5");
  });

  it("starts from the number kept in this browser and says nothing is sent to the server", async () => {
    window.localStorage.setItem(LIMIT_KEY, "2");
    const fetchMock = world();
    renderWithClient(<RecommendationStudio />);
    await waitFor(() =>
      expect(urls(fetchMock)).toContain("/api/recommendations?limit=2"),
    );
    expect(screen.getByLabelText("表示件数（種類ごと）")).toHaveValue("2");
    expect(screen.getByText(/このブラウザにだけ保存します/)).toBeVisible();
    expect(fetchMock.mock.calls.some(([, i]) => i?.method === "PUT")).toBe(
      false,
    );
  });

  it("says plainly that growth and contribution are not built yet", async () => {
    world();
    renderWithClient(<RecommendationStudio />);
    await screen.findAllByTestId("studio-card");
    fireEvent.click(screen.getByRole("button", { name: /成長/ }));
    expect(screen.getByTestId("studio-other")).toHaveTextContent("未実装");
    expect(screen.queryByTestId("studio-card")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /貢献/ }));
    expect(screen.getByTestId("studio-other")).toHaveTextContent("未実装");
  });

  it("sends work to Team Context only where it is on, and does not mix it in", async () => {
    world(MIXED, INVEST, true);
    renderWithClient(<RecommendationStudio />);
    fireEvent.click(await screen.findByRole("button", { name: /仕事/ }));
    expect(
      await screen.findByRole("link", { name: "チーム・案件を開く" }),
    ).toHaveAttribute("href", "/tci");
    expect(screen.queryByTestId("studio-card")).toBeNull();
  });

  it("says Team Context is off when it is off", async () => {
    world(MIXED, INVEST, false);
    renderWithClient(<RecommendationStudio />);
    fireEvent.click(await screen.findByRole("button", { name: /仕事/ }));
    expect(
      await screen.findByText("この環境では、有効になっていません。"),
    ).toBeVisible();
    expect(
      screen.queryByRole("link", { name: "チーム・案件を開く" }),
    ).toBeNull();
  });

  it("fails one section without breaking the others, with a retry", async () => {
    world(MIXED, new Response("{}", { status: 500 }));
    renderWithClient(<RecommendationStudio />);
    const list = await sections();
    await waitFor(() =>
      expect(within(list[2]!).getByRole("alert")).toHaveTextContent(
        "読み込めませんでした",
      ),
    );
    expect(
      within(list[2]!).getByRole("button", { name: "再試行" }),
    ).toBeVisible();
    await waitFor(() =>
      expect(within(list[0]!).getAllByTestId("studio-card")).toHaveLength(2),
    );
  });

  it("shows an empty kind with a plain sentence", async () => {
    world({ items: [] }, { items: [] });
    renderWithClient(<RecommendationStudio />);
    await waitFor(() =>
      expect(screen.getAllByText("いま、出せる人はいません。")).toHaveLength(3),
    );
  });

  it("narrows only the investment section to a public skill, and keeps the choice nowhere", async () => {
    const fetchMock = world();
    renderWithClient(<RecommendationStudio />);
    await screen.findAllByTestId("studio-card");
    const sections = await screen.findAllByTestId("studio-section");
    expect(
      within(sections[0]!).queryByLabelText("公開スキルで絞る"),
    ).toBeNull();
    expect(
      within(sections[1]!).queryByLabelText("公開スキルで絞る"),
    ).toBeNull();
    const select = within(sections[2]!).getByLabelText("公開スキルで絞る");
    await screen.findByRole("option", { name: "Cloud Architecture" });
    fireEvent.change(select, { target: { value: "Cloud Architecture" } });
    await waitFor(() =>
      expect(urls(fetchMock)).toContain(
        "/api/recommendations/investment?limit=3&skill=Cloud+Architecture",
      ),
    );
    // The blended list is not asked again with a skill; nothing is written to the browser.
    expect(
      urls(fetchMock)
        .filter((u) => u.includes("skill="))
        .every((u) => u.includes("/investment")),
    ).toBe(true);
    expect(window.localStorage.length).toBe(0);
    expect(fetchMock.mock.calls.some(([, i]) => i?.method === "PUT")).toBe(
      false,
    );
  });

  it("says the order of the third section is not a rank and uses no skill count or role", async () => {
    world();
    renderWithClient(<RecommendationStudio />);
    await screen.findAllByTestId("studio-card");
    expect(
      screen.getByText(
        /公開スキルの数や役職と関係なく、週ごとに入れ替わります/,
      ),
    ).toBeVisible();
    expect(screen.queryByText(/共通のつながり/)).toBeNull();
  });
});
