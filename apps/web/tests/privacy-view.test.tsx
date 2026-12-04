import {
  cleanup,
  fireEvent,
  screen,
  waitFor,
  within,
} from "@testing-library/react";

import { PrivacyView } from "../features/settings/privacy-view";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/settings/privacy",
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const skill = (id: string, isPublic: boolean) => ({
  declaredAt: "2026-11-01T00:00:00Z",
  isPublic,
  name: `スキル${id}`,
  skillId: id,
});

function world(
  start: {
    enabled?: boolean;
    skills?: ReturnType<typeof skill>[];
    tci?: boolean;
  } = {},
) {
  const state = { enabled: start.enabled ?? false };
  const fetchMock = mockFetch({
    "/api/me/profile-view-sharing": (init?: RequestInit) => {
      if (init?.method === "PUT")
        state.enabled = JSON.parse(String(init.body)).enabled;
      return { enabled: state.enabled };
    },
    "/api/me/profile-views": () => ({
      sharingEnabled: state.enabled,
      viewers: [],
      windowDays: 30,
    }),
    "/api/me/skills": { skills: start.skills ?? [] },
    "/api/people/me": { displayName: "Test Person", personId: "p" },
    "/api/tci/features": { tci: start.tci ?? false },
  });
  return { fetchMock, state };
}

const rows = () => screen.findAllByTestId("privacy-row");
const puts = (m: ReturnType<typeof mockFetch>) =>
  m.mock.calls.filter(([, init]) => init?.method === "PUT");

describe("Sharing and consent", () => {
  it("says, for each kind of information, who sees it, what for, until when and the state", async () => {
    world({ skills: [skill("a", true), skill("b", false), skill("c", false)] });
    renderWithClient(<PrivacyView />);
    expect(
      await screen.findByRole("heading", { level: 1, name: "公開範囲と同意" }),
    ).toBeVisible();
    const list = await rows();
    expect(list).toHaveLength(2);
    for (const row of list) {
      for (const label of [
        "誰に見えるか",
        "何のために",
        "いつまで",
        "いまの状態",
      ])
        expect(within(row).getByText(label)).toBeVisible();
    }
    await waitFor(() =>
      expect(screen.getByTestId("privacy-state-skills")).toHaveTextContent(
        "公開 1 件・非公開 2 件",
      ),
    );
    expect(list[0]).toHaveTextContent("最初は非公開です");
  });

  it("starts as not agreed and does not pre-tick anything", async () => {
    world();
    renderWithClient(<PrivacyView />);
    await waitFor(() =>
      expect(screen.getByTestId("privacy-state-views")).toHaveTextContent(
        "未同意",
      ),
    );
    expect(screen.queryByRole("checkbox")).toBeNull();
    expect(screen.getByRole("button", { name: "同意する" })).toBeVisible();
    expect(
      screen.queryByTestId("privacy-state-views")?.textContent,
    ).not.toMatch(/同意済み/);
  });

  it("records the agreement only when the member presses the button", async () => {
    const { fetchMock } = world();
    renderWithClient(<PrivacyView />);
    await screen.findByRole("button", { name: "同意する" });
    expect(puts(fetchMock)).toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: "同意する" }));
    await waitFor(() =>
      expect(screen.getByTestId("privacy-state-views")).toHaveTextContent(
        "同意済み",
      ),
    );
    const [, init] = puts(fetchMock)[0] as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toEqual({ enabled: true });
  });

  it("asks before withdrawing, says what is erased, and does nothing if the member backs out", async () => {
    const { fetchMock } = world({ enabled: true });
    renderWithClient(<PrivacyView />);
    fireEvent.click(
      await screen.findByRole("button", { name: "同意を取り消す" }),
    );
    const ask = screen.getByRole("group", { name: "同意を取り消す" });
    expect(ask).toHaveTextContent("すべて消えます");
    expect(puts(fetchMock)).toHaveLength(0);
    fireEvent.click(within(ask).getByRole("button", { name: "やめる" }));
    expect(screen.queryByRole("group", { name: "同意を取り消す" })).toBeNull();
    expect(puts(fetchMock)).toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: "同意を取り消す" }));
    fireEvent.click(
      within(screen.getByRole("group", { name: "同意を取り消す" })).getByRole(
        "button",
        { name: "取り消す" },
      ),
    );
    await waitFor(() =>
      expect(screen.getByTestId("privacy-state-views")).toHaveTextContent(
        "未同意",
      ),
    );
    const [, init] = puts(fetchMock)[0] as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toEqual({ enabled: false });
  });

  it("shows a Team Context row only where Team Context is on, and says it is the member's alone", async () => {
    world({ tci: true });
    renderWithClient(<PrivacyView />);
    await waitFor(async () => expect(await rows()).toHaveLength(3));
    const tci = (await rows())[2]!;
    expect(tci).toHaveTextContent("PL・管理者を含め、ほかの人には見えません");
    expect(tci).toHaveTextContent("期限は未決");
  });

  it("is honest about what is not there: no integrations, no history of withdrawn consent", async () => {
    world();
    renderWithClient(<PrivacyView />);
    const section = await screen.findByRole("region", {
      name: "ここに無いもの",
    });
    expect(section).toHaveTextContent("連携は、していません");
    expect(section).toHaveTextContent(
      "同意を取り消した履歴は、まだ記録していません",
    );
    expect(screen.queryByText(/Teams.*接続済み|連携済み/)).toBeNull();
  });

  it("shows a failure and a retry for one row without breaking the others", async () => {
    mockFetch({
      "/api/me/profile-views": {
        sharingEnabled: false,
        viewers: [],
        windowDays: 30,
      },
      "/api/me/skills": new Response("{}", { status: 500 }),
      "/api/tci/features": { tci: false },
    });
    renderWithClient(<PrivacyView />);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "読み込めませんでした",
    );
    expect(screen.getByRole("button", { name: "再試行" })).toBeVisible();
    await waitFor(() =>
      expect(screen.getByTestId("privacy-state-views")).toHaveTextContent(
        "未同意",
      ),
    );
  });

  it("uses no score, rank or percentage", async () => {
    world({ tci: true, skills: [skill("a", true)] });
    const { container } = renderWithClient(<PrivacyView />);
    await rows();
    expect(container.textContent).not.toMatch(/%|％|スコア|順位|達成率/);
  });
});
