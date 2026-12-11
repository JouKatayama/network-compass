import { cleanup, screen } from "@testing-library/react";

import { NetworkHealthView } from "../features/network-health/network-health-view";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/network/health",
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const HEALTH = {
  activeCount: 23,
  activeRatio: 0.575,
  avgChannelDiversity: 0.4,
  avgReciprocity: 0.5,
  avgRelationshipStrength: 0.45,
  closeCount: 5,
  dormantCount: 7,
  reconnectDueCount: 1,
  renewalCount: 2,
  totalConnections: 40,
  weakTieCount: 4,
};

describe("Network health", () => {
  it("shows the active relationships as a count out of the total, in words", async () => {
    mockFetch({
      "/api/network-health": HEALTH,
      "/api/people/me": { displayName: "Test Person", personId: "p" },
    });
    renderWithClient(<NetworkHealthView />);
    expect(await screen.findByTestId("health-active-count")).toHaveTextContent(
      "23 / 40",
    );
  });

  it("has no percentage, progress bar or meter", async () => {
    mockFetch({
      "/api/network-health": HEALTH,
      "/api/people/me": { displayName: "Test Person", personId: "p" },
    });
    const { container } = renderWithClient(<NetworkHealthView />);
    await screen.findByTestId("health-active-count");
    expect(
      container.querySelector("[role='progressbar'], progress, meter"),
    ).toBeNull();
    expect(container.querySelector("main")?.textContent).not.toMatch(/%|％/);
  });
});
