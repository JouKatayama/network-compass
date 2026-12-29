import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";

import { ConnectView } from "../features/connect/connect-view";
import { NetworkHealthView } from "../features/network-health/network-health-view";
import { NetworkRampView } from "../features/ramp/network-ramp-view";
import { ScoutView } from "../features/scout/scout-view";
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
const ME = { "/api/people/me": new Response("{}", { status: 404 }) };
const SKILLS = { skills: [{ name: "要件定義", skillId: "skill-req" }] };

/** FR-NET-05.8, 07.5, 08.6, 10.5, 11.6: a failure is said as one, never shown as "nobody". */
describe("a failed load is not an empty result", () => {
  it("Network Ramp says it could not load, with the rail and a retry", async () => {
    const fetchMock = mockFetch({ ...ME, "/api/network-ramp": FAILED });
    renderWithClient(<NetworkRampView />);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "提案が無いという意味ではありません",
    );
    expect(screen.getByRole("navigation")).toBeInTheDocument();
    const before = fetchMock.mock.calls.length;
    fireEvent.click(screen.getByRole("button", { name: "もう一度読み込む" }));
    await waitFor(() =>
      expect(fetchMock.mock.calls.length).toBeGreaterThan(before),
    );
  });

  it("Network health raises an alert with a retry", async () => {
    mockFetch({ ...ME, "/api/network-health": FAILED });
    renderWithClient(<NetworkHealthView />);
    const alert = await screen.findByRole("alert");
    expect(alert).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "もう一度読み込む" }),
    ).toBeVisible();
  });

  it("Scout does not say nobody has the skill when the search failed", async () => {
    mockFetch({ ...ME, "/api/scout": FAILED, "/api/skills": SKILLS });
    renderWithClient(<ScoutView />);
    const input = await screen.findByRole("combobox");
    fireEvent.focus(input);
    fireEvent.mouseDown(
      await screen.findByRole("option", { name: /要件定義/ }),
    );
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "結果が 0 件だったのではありません",
    );
    expect(document.querySelector(".scout-empty")).toBeNull();
  });

  it("Connect does not say nobody was found when the search failed", async () => {
    mockFetch({
      ...ME,
      "/api/business-networking": FAILED,
      "/api/skills": SKILLS,
    });
    renderWithClient(<ConnectView />);
    await screen.findByRole("option", { name: "要件定義" });
    fireEvent.change(screen.getByRole("combobox"), {
      target: { value: "skill-req" },
    });
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "結果が 0 件だったのではありません",
    );
    expect(screen.queryByText(/人が見つかりました/)).toBeNull();
  });
});
