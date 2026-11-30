import {
  cleanup,
  fireEvent,
  screen,
  waitFor,
  within,
} from "@testing-library/react";

import { InsightsSection } from "../features/home/insights-section";
import { insightHref, type InsightsResponseSchema } from "../lib/api/insights";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/",
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

const ORG = "0e1c1c9e-5a58-4b4f-8d38-3a1f6f2c9a11";
const NOTICE =
  "気づきは、あなたの記録からだけ作っています。あなた以外には表示されず、評価や配置には使われません。見たことも、記録しません。";

const BODY: InsightsResponseSchema = {
  items: [
    {
      action: {
        kind: "PEOPLE_SEARCH",
        label: "Strategy & Consultingのメンバーを探す",
        organizationId: ORG,
      },
      basis:
        "あなたが記録したつながりに、この本部の人がまだいないためです。つながりがないことは、あなたの評価とは関係ありません。",
      headline: "Strategy & Consultingの人とも、つながりを広げられます",
      insightId: `org_bridge:${ORG}`,
      kind: "ORG_BRIDGE",
    },
    {
      action: { kind: "SETTINGS_SKILLS", label: "スキルの公開設定を開く" },
      basis:
        "プロフィールにスキルがありますが、すべて非公開です。公開するかどうかは、あなたが決めます。公開しなくても不利益はなく、いつでも非公開に戻せます。",
      headline: "スキルを公開すると、教えてほしい人に見つけてもらえます",
      insightId: "skill_visibility",
      kind: "SKILL_VISIBILITY",
    },
  ],
  notice: NOTICE,
};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const asked = (fetchMock: ReturnType<typeof mockFetch>) =>
  fetchMock.mock.calls.map(([url]) => String(url));

describe("InsightsSection — what the person sees", () => {
  it("shows each insight with its reason and one place to go next", async () => {
    mockFetch({ "/api/insights": BODY });
    renderWithClient(<InsightsSection />);
    const cards = await screen.findAllByRole("listitem");
    expect(cards).toHaveLength(2);
    const first = cards[0] as HTMLElement;
    expect(within(first).getByRole("heading", { level: 3 })).toHaveTextContent(
      "Strategy & Consultingの人とも、つながりを広げられます",
    );
    expect(first).toHaveTextContent("なぜ表示されているか:");
    expect(first).toHaveTextContent("あなたの評価とは関係ありません");
    const link = within(first).getByRole("link");
    expect(link).toHaveTextContent("Strategy & Consultingのメンバーを探す");
    expect(link).toHaveAttribute("href", `/people?organizationId=${ORG}`);
  });

  it("points the skill invitation at the skills settings, and says declining costs nothing", async () => {
    mockFetch({ "/api/insights": BODY });
    renderWithClient(<InsightsSection />);
    const second = (await screen.findAllByRole("listitem"))[1] as HTMLElement;
    expect(within(second).getByRole("link")).toHaveAttribute(
      "href",
      "/settings#skills-heading",
    );
    expect(second).toHaveTextContent("公開しなくても不利益はなく");
  });

  it("says who can see it and that nothing is recorded", async () => {
    mockFetch({ "/api/insights": BODY });
    renderWithClient(<InsightsSection />);
    expect(await screen.findByText(NOTICE)).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { level: 2, name: "気づき" }),
    ).toBeInTheDocument();
  });

  it("shows nothing at all when there is nothing to say", async () => {
    const fetchMock = mockFetch({
      "/api/insights": { items: [], notice: NOTICE },
    });
    const { container } = renderWithClient(<InsightsSection />);
    await waitFor(() => expect(asked(fetchMock)).toContain("/api/insights"));
    await new Promise((resolve) => setTimeout(resolve, 30));
    expect(container).toBeEmptyDOMElement();
  });

  it("shows nothing, and no error, when the request fails", async () => {
    mockFetch({ "/api/insights": new Response("{}", { status: 500 }) });
    const { container } = renderWithClient(<InsightsSection />);
    await new Promise((resolve) => setTimeout(resolve, 60));
    expect(container).toBeEmptyDOMElement();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("asks only for the person's own insights and nothing else", async () => {
    const fetchMock = mockFetch({ "/api/insights": BODY });
    renderWithClient(<InsightsSection />);
    await screen.findAllByRole("listitem");
    expect(asked(fetchMock)).toEqual(["/api/insights"]);
    for (const call of fetchMock.mock.calls) {
      expect((call[1] as RequestInit | undefined)?.method ?? "GET").toBe("GET");
    }
  });

  it("uses no word of judgement, prediction or ranking", async () => {
    mockFetch({ "/api/insights": BODY });
    renderWithClient(<InsightsSection />);
    await screen.findAllByRole("listitem");
    expect(document.body.textContent ?? "").not.toMatch(
      /孤立|離職|リスク|スコア|順位|ランキング|相性|不足|足りない|遅れ|⚠/,
    );
  });

  it("does not react to a click by sending anything (nothing is recorded)", async () => {
    const fetchMock = mockFetch({ "/api/insights": BODY });
    renderWithClient(<InsightsSection />);
    const link = within(
      (await screen.findAllByRole("listitem"))[0] as HTMLElement,
    ).getByRole("link");
    link.addEventListener("click", (e) => e.preventDefault());
    fireEvent.click(link);
    await new Promise((resolve) => setTimeout(resolve, 30));
    expect(asked(fetchMock)).toEqual(["/api/insights"]);
  });
});

describe("insightHref — only two places are ever linked to", () => {
  it("builds the organisation search link and the settings link", () => {
    expect(
      insightHref({ kind: "PEOPLE_SEARCH", label: "x", organizationId: ORG }),
    ).toBe(`/people?organizationId=${ORG}`);
    expect(insightHref({ kind: "SETTINGS_SKILLS", label: "x" })).toBe(
      "/settings#skills-heading",
    );
  });

  it("gives no link for a search without an organisation or for a kind it does not know", () => {
    expect(insightHref({ kind: "PEOPLE_SEARCH", label: "x" })).toBeNull();
    expect(
      insightHref({
        kind: "https://evil.example" as unknown as "PEOPLE_SEARCH",
        label: "x",
        organizationId: ORG,
      }),
    ).toBeNull();
  });

  it("escapes what it puts in the address", () => {
    expect(
      insightHref({
        kind: "PEOPLE_SEARCH",
        label: "x",
        organizationId: "a&b=c",
      }),
    ).toBe("/people?organizationId=a%26b%3Dc");
  });
});
