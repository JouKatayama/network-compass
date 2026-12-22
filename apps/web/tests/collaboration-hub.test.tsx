import { cleanup, screen, waitFor, within } from "@testing-library/react";

import { CollaborationHub } from "../features/collaboration/collaboration-hub";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/collaboration",
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function open(features: unknown) {
  const fetchMock = mockFetch({ "/api/tste/features": features });
  vi.stubGlobal("fetch", fetchMock);
  renderWithClient(<CollaborationHub />);
  return fetchMock;
}

describe("CollaborationHub", () => {
  it("links each drafting tool to its page", () => {
    open({ capabilityGraph: false, v3Scenarios: false });
    for (const [id, name, href] of [
      ["communication", "伝え方の下書き", "/collaboration/communication"],
      ["leadership", "リーダーの準備", "/collaboration/leadership"],
      ["rules", "ルールの見直し", "/team-improvement/rules"],
    ] as const) {
      expect(
        within(screen.getByTestId(`collab-${id}`)).getByRole("link", { name }),
      ).toHaveAttribute("href", href);
    }
  });

  it("links Re:Align only where it is on", async () => {
    open({ v3Scenarios: true });
    const card = screen.getByTestId("collab-realign");
    await waitFor(() =>
      expect(
        within(card).getByRole("link", { name: /Re:Align/ }),
      ).toHaveAttribute("href", "/tste/scenarios"),
    );
    cleanup();
    open({ v3Scenarios: false });
    await waitFor(() =>
      expect(screen.getByTestId("collab-realign")).toHaveTextContent(
        "有効になっていません",
      ),
    );
    expect(
      within(screen.getByTestId("collab-realign")).queryByRole("link"),
    ).toBeNull();
  });

  it("treats an unreadable switch as off", async () => {
    open(new Response(JSON.stringify({ v3Scenarios: true }), { status: 500 }));
    await waitFor(() =>
      expect(screen.getByTestId("collab-realign")).toHaveTextContent(
        "有効になっていません",
      ),
    );
  });

  it("says Team Agreement is not there yet, without a link", () => {
    open({ v3Scenarios: true });
    const card = screen.getByTestId("collab-agreement");
    expect(card).toHaveTextContent("承認を待っています");
    expect(within(card).queryByRole("link")).toBeNull();
  });

  it("collects no chat and shows no score", () => {
    open({ v3Scenarios: false });
    const main = screen.getByRole("main");
    expect(main).toHaveTextContent("チャットや会話の内容は集めません");
    expect(main.textContent ?? "").not.toMatch(/%|％|スコア|温度感|リスク/);
  });
});
