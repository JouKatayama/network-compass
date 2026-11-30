import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";

import { ExploreView } from "../features/explore/explore-view";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/people",
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

const ORG = "0e1c1c9e-5a58-4b4f-8d38-3a1f6f2c9a11";

const PAGE = {
  items: [
    {
      person: {
        avatarUrl: null,
        displayName: "Aoki Satomi",
        location: "Tokyo",
        organization: { id: ORG, name: "Strategy & Consulting" },
        personId: "00000000-0000-4000-8000-000000000001",
        role: "Strategy Consultant",
      },
    },
  ],
};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const searches = (fetchMock: ReturnType<typeof mockFetch>) =>
  fetchMock.mock.calls
    .map(([url]) => String(url))
    .filter((u) => u.startsWith("/api/people/search"));

describe("ExploreView — the organisation filter", () => {
  it("searches within the organisation it was opened with and says so", async () => {
    const fetchMock = mockFetch({
      "/api/people/search": PAGE,
      "/api/skills": { skills: [] },
    });
    renderWithClient(<ExploreView initialOrganizationId={ORG} />);
    expect(await screen.findByText("Aoki Satomi")).toBeInTheDocument();
    const first = new URL(searches(fetchMock)[0] ?? "", "http://localhost");
    expect(first.searchParams.get("organizationId")).toBe(ORG);
    expect(screen.getByText("本部で絞り込み中")).toBeInTheDocument();
    expect(screen.getAllByText("Strategy & Consulting").length).toBeGreaterThan(
      0,
    );
  });

  it("drops the filter when the person clears it", async () => {
    const fetchMock = mockFetch({
      "/api/people/search": PAGE,
      "/api/skills": { skills: [] },
    });
    renderWithClient(<ExploreView initialOrganizationId={ORG} />);
    await screen.findByText("Aoki Satomi");
    fireEvent.click(
      screen.getByRole("button", { name: "本部の絞り込みを解除" }),
    );
    await waitFor(() => {
      const last = new URL(
        searches(fetchMock).at(-1) ?? "",
        "http://localhost",
      );
      expect(last.searchParams.has("organizationId")).toBe(false);
    });
    expect(screen.queryByText("本部で絞り込み中")).toBeNull();
  });

  it("opens with no organisation filter when none is given", async () => {
    const fetchMock = mockFetch({
      "/api/people/search": PAGE,
      "/api/skills": { skills: [] },
    });
    renderWithClient(<ExploreView />);
    await screen.findByText("Aoki Satomi");
    for (const url of searches(fetchMock))
      expect(
        new URL(url, "http://localhost").searchParams.has("organizationId"),
      ).toBe(false);
    expect(screen.queryByText("本部で絞り込み中")).toBeNull();
  });

  it("says nothing matched when the organisation has no one to show", async () => {
    mockFetch({
      "/api/people/search": { items: [] },
      "/api/skills": { skills: [] },
    });
    renderWithClient(<ExploreView initialOrganizationId={ORG} />);
    expect(
      await screen.findByText("条件に合うメンバーが見つかりませんでした。"),
    ).toBeInTheDocument();
  });
});
