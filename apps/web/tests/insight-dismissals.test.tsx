import {
  cleanup,
  fireEvent,
  screen,
  waitFor,
  within,
} from "@testing-library/react";

import { InsightsSection } from "../features/home/insights-section";
import type { InsightsResponseSchema } from "../lib/api/insights";
import {
  DISMISS_DAYS,
  DISMISSALS_KEY,
  dismissedIds,
  dismissInsight,
} from "../lib/insight-dismissals";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/",
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

const DAY = 24 * 60 * 60 * 1000;
const NOW = 1_800_000_000_000;
const ORG = "0e1c1c9e-5a58-4b4f-8d38-3a1f6f2c9a11";
const BRIDGE = `org_bridge:${ORG}`;

const BODY: InsightsResponseSchema = {
  items: [
    {
      action: {
        kind: "PEOPLE_SEARCH",
        label: "Strategy & Consultingのメンバーを探す",
        organizationId: ORG,
      },
      basis: "この本部の人が、まだ記録にいないためです。",
      headline: "Strategy & Consultingの人とも、つながりを広げられます",
      insightId: BRIDGE,
      kind: "ORG_BRIDGE",
    },
    {
      action: { kind: "SETTINGS_SKILLS", label: "スキルの公開設定を開く" },
      basis: "スキルがすべて非公開です。",
      headline: "スキルを公開すると、見つけてもらえます",
      insightId: "skill_visibility",
      kind: "SKILL_VISIBILITY",
    },
  ],
  notice: "気づきは、あなたの記録からだけ作っています。",
};

class MemoryStore {
  data = new Map<string, string>();
  getItem(key: string) {
    return this.data.get(key) ?? null;
  }
  setItem(key: string, value: string) {
    this.data.set(key, value);
  }
}

beforeEach(() => window.localStorage.clear());
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("dismissedIds / dismissInsight — the browser-only memory", () => {
  it("remembers an insight for 30 days and not a moment longer", () => {
    const store = new MemoryStore();
    expect(dismissInsight(BRIDGE, NOW, store)).toBe(true);
    expect(dismissedIds(NOW + 1, store).has(BRIDGE)).toBe(true);
    expect(dismissedIds(NOW + DISMISS_DAYS * DAY - 1, store).has(BRIDGE)).toBe(
      true,
    );
    expect(dismissedIds(NOW + DISMISS_DAYS * DAY, store).has(BRIDGE)).toBe(
      false,
    );
  });

  it("is 30 days", () => {
    expect(DISMISS_DAYS).toBe(30);
  });

  it("keeps only the insight id and a time, nothing about the person or the page", () => {
    const store = new MemoryStore();
    dismissInsight(BRIDGE, NOW, store);
    expect([...store.data.keys()]).toEqual([DISMISSALS_KEY]);
    expect(JSON.parse(store.data.get(DISMISSALS_KEY) ?? "")).toEqual({
      [BRIDGE]: NOW,
    });
  });

  it("drops expired entries when it writes, so the list cannot grow without end", () => {
    const store = new MemoryStore();
    dismissInsight("old", NOW - 31 * DAY, store);
    dismissInsight(BRIDGE, NOW, store);
    expect(
      Object.keys(JSON.parse(store.data.get(DISMISSALS_KEY) ?? "")),
    ).toEqual([BRIDGE]);
  });

  it("keeps at most 50 entries, the newest", () => {
    const store = new MemoryStore();
    for (let i = 0; i < 60; i += 1) dismissInsight(`id${i}`, NOW + i, store);
    const ids = dismissedIds(NOW + 100, store);
    expect(ids.size).toBe(50);
    expect(ids.has("id59")).toBe(true);
    expect(ids.has("id0")).toBe(false);
  });

  it("treats damaged or odd stored data as nothing set aside", () => {
    for (const raw of [
      "not json",
      "[]",
      "null",
      '"text"',
      '{"a":"yesterday"}',
      `{"a":${NOW + 5 * DAY}}`,
    ]) {
      const store = new MemoryStore();
      store.setItem(DISMISSALS_KEY, raw);
      expect(dismissedIds(NOW, store).size, raw).toBe(0);
    }
  });

  it("refuses an empty or over-long id, and works when storage is blocked", () => {
    const store = new MemoryStore();
    expect(dismissInsight("", NOW, store)).toBe(false);
    expect(dismissInsight("x".repeat(101), NOW, store)).toBe(false);
    expect(store.data.size).toBe(0);
    expect(dismissInsight(BRIDGE, NOW, null)).toBe(false);
    expect(dismissedIds(NOW, null).size).toBe(0);
    const broken = {
      getItem: () => {
        throw new Error("blocked");
      },
      setItem: () => {
        throw new Error("blocked");
      },
    };
    expect(dismissInsight(BRIDGE, NOW, broken)).toBe(false);
    expect(dismissedIds(NOW, broken).size).toBe(0);
  });
});

describe("InsightsSection — setting an insight aside", () => {
  const cards = () => screen.findAllByRole("listitem");

  it("offers 'not now' on each card and says where the mark is kept", async () => {
    mockFetch({ "/api/insights": BODY });
    renderWithClient(<InsightsSection />);
    for (const card of await cards()) {
      expect(
        within(card).getByRole("button", { name: /今は表示しない$/ }),
      ).toBeInTheDocument();
    }
    expect(document.body).toHaveTextContent("このブラウザにだけ印が残ります");
    expect(document.body).toHaveTextContent("30日たつと消え");
  });

  it("removes that card at once and leaves the other", async () => {
    mockFetch({ "/api/insights": BODY });
    renderWithClient(<InsightsSection />);
    const first = (await cards())[0] as HTMLElement;
    fireEvent.click(within(first).getByRole("button"));
    const rest = await cards();
    expect(rest).toHaveLength(1);
    expect(rest[0]).toHaveTextContent("スキルを公開すると");
  });

  it("stays away after the page is opened again, and the mark holds only the id and a time", async () => {
    mockFetch({ "/api/insights": BODY });
    const first = renderWithClient(<InsightsSection />);
    fireEvent.click(
      within((await cards())[0] as HTMLElement).getByRole("button"),
    );
    first.unmount();
    renderWithClient(<InsightsSection />);
    const shown = await cards();
    expect(shown).toHaveLength(1);
    expect(shown[0]).not.toHaveTextContent("Strategy");
    const stored = JSON.parse(
      window.localStorage.getItem(DISMISSALS_KEY) ?? "{}",
    ) as Record<string, number>;
    expect(Object.keys(stored)).toEqual([BRIDGE]);
    expect(typeof stored[BRIDGE]).toBe("number");
  });

  it("brings it back after 30 days if it still applies", async () => {
    window.localStorage.setItem(
      DISMISSALS_KEY,
      JSON.stringify({ [BRIDGE]: Date.now() - 31 * DAY }),
    );
    mockFetch({ "/api/insights": BODY });
    renderWithClient(<InsightsSection />);
    expect(await cards()).toHaveLength(2);
  });

  it("shows nothing at all once every card is set aside", async () => {
    mockFetch({ "/api/insights": BODY });
    const { container } = renderWithClient(<InsightsSection />);
    await cards();
    fireEvent.click(
      within((await cards())[0] as HTMLElement).getByRole("button"),
    );
    fireEvent.click(
      within((await cards())[0] as HTMLElement).getByRole("button"),
    );
    await waitFor(() => expect(container).toBeEmptyDOMElement());
  });

  it("still removes the card when the browser refuses to store the mark", async () => {
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    mockFetch({ "/api/insights": BODY });
    renderWithClient(<InsightsSection />);
    fireEvent.click(
      within((await cards())[0] as HTMLElement).getByRole("button"),
    );
    expect(await cards()).toHaveLength(1);
  });

  it("sends nothing to the server when one is set aside", async () => {
    const fetchMock = mockFetch({ "/api/insights": BODY });
    renderWithClient(<InsightsSection />);
    fireEvent.click(
      within((await cards())[0] as HTMLElement).getByRole("button"),
    );
    await new Promise((resolve) => setTimeout(resolve, 30));
    expect(fetchMock.mock.calls.map(([url]) => String(url))).toEqual([
      "/api/insights",
    ]);
    for (const call of fetchMock.mock.calls) {
      expect((call[1] as RequestInit | undefined)?.method ?? "GET").toBe("GET");
    }
  });
});
