import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";

import { HomeScreen } from "../features/home/home-screen";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/",
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const FAILED = () => new Response("{}", { status: 500 });

const RECONNECT = {
  category: "RECONNECT",
  lastContactAt: "2026-03-01T00:00:00Z",
  person: {
    displayName: "メンバーA",
    location: null,
    organizationId: "o1",
    organizationName: "サンプル組織",
    personId: "p1",
    role: null,
    skillNames: [],
  },
  reasonCode: "STRONG_PAST_RELATIONSHIP",
  reasonText: "メンバーAを出した理由の説明です。",
};

describe("Home", () => {
  it("still shows the other parts when only the suggestions fail (FR-NET-01.7)", async () => {
    mockFetch({
      "/api/people/me": new Response("{}", { status: 404 }),
      "/api/recommendations": FAILED,
    });
    renderWithClient(<HomeScreen />);
    expect(
      await screen.findByText(/おすすめを読み込めませんでした/),
    ).toBeVisible();
    expect(
      screen.getByText(/おすすめが無いという意味ではありません/),
    ).toBeVisible();
    expect(
      screen.getByRole("button", { name: "もう一度読み込む" }),
    ).toBeVisible();
    // The page is there: the header, the work hub and the link to the network.
    expect(screen.getByRole("heading", { level: 1 })).toBeVisible();
    expect(screen.queryByText(/ページを更新してください/)).toBeNull();
  });

  it("names the dismiss button by the person and says when the answer is saved (FR-NET-01.9)", async () => {
    let posted = 0;
    mockFetch({
      "/api/people/me": new Response("{}", { status: 404 }),
      "/api/recommendations": { items: [RECONNECT] },
      "/api/recommendations/feedback": () => {
        posted += 1;
        return {};
      },
    });
    renderWithClient(<HomeScreen />);
    const dismiss = await screen.findByRole("button", {
      name: /今はいい.*メンバーA/,
    });
    fireEvent.click(dismiss);
    await waitFor(() => expect(posted).toBe(1));
    await waitFor(() =>
      expect(document.querySelector(".rec-feedback-note")).toHaveTextContent(
        "メンバーA: 今はいい（28日間非表示）",
      ),
    );
  });

  it("says when the answer could not be saved", async () => {
    mockFetch({
      "/api/people/me": new Response("{}", { status: 404 }),
      "/api/recommendations": { items: [RECONNECT] },
      "/api/recommendations/feedback": FAILED,
    });
    renderWithClient(<HomeScreen />);
    fireEvent.click(
      await screen.findByRole("button", { name: /今はいい.*メンバーA/ }),
    );
    await waitFor(() =>
      expect(document.querySelector(".rec-feedback-note")).toHaveTextContent(
        "保存できませんでした",
      ),
    );
  });
});
