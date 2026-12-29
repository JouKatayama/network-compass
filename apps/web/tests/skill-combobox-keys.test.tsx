import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";

import { ScoutView } from "../features/scout/scout-view";
import { SettingsView } from "../features/settings/settings-view";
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

const SKILLS = {
  skills: [
    { name: "要件定義", skillId: "skill-req" },
    { name: "設計レビュー", skillId: "skill-review" },
  ],
};

/** FR-NET-10.4, 12.4: a suggestion can be chosen with ArrowDown and Enter alone. */
describe("skill suggestions by keyboard", () => {
  it("Scout: ArrowDown marks an option, Enter searches for it, Escape closes", async () => {
    const fetchMock = mockFetch({
      "/api/people/me": new Response("{}", { status: 404 }),
      "/api/scout": { items: [], skillName: "設計レビュー" },
      "/api/skills": SKILLS,
    });
    renderWithClient(<ScoutView />);
    const box = await screen.findByRole("combobox");
    fireEvent.focus(box);
    await screen.findByRole("listbox");
    fireEvent.keyDown(box, { key: "ArrowDown" });
    fireEvent.keyDown(box, { key: "ArrowDown" });
    const marked = screen.getByRole("option", { name: "設計レビュー" });
    expect(marked).toHaveAttribute("aria-selected", "true");
    expect(box).toHaveAttribute("aria-activedescendant", marked.id);
    fireEvent.keyDown(box, { key: "Enter" });
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(([url]) =>
          String(url).includes("/api/scout?skillId=skill-review"),
        ),
      ).toBe(true),
    );
    expect(box).toHaveValue("設計レビュー");
    fireEvent.keyDown(box, { key: "ArrowDown" });
    fireEvent.keyDown(box, { key: "Escape" });
    expect(screen.queryByRole("listbox")).toBeNull();
  });

  it("Settings: ArrowDown and Enter add the marked skill", async () => {
    const fetchMock = mockFetch({
      "/api/me/profile-view-sharing": { enabled: false },
      "/api/me/profile-views": {
        sharingEnabled: false,
        viewers: [],
        windowDays: 30,
      },
      "/api/me/skills": (init?: RequestInit) =>
        init?.method === "POST" ? {} : { skills: [] },
      "/api/people/me": {
        displayName: "Test Person",
        location: null,
        personId: "00000000-0000-0000-0000-000000000001",
        role: null,
      },
      "/api/skills": SKILLS,
    });
    renderWithClient(<SettingsView />);
    const box = await screen.findByRole("combobox", {
      name: "スキルを検索して追加…",
    });
    fireEvent.focus(box);
    await screen.findByRole("option", { name: "要件定義" });
    fireEvent.keyDown(box, { key: "ArrowDown" });
    fireEvent.keyDown(box, { key: "Enter" });
    await waitFor(() => {
      const post = fetchMock.mock.calls.find(
        ([url, init]) =>
          String(url) === "/api/me/skills" && init?.method === "POST",
      );
      expect(JSON.parse(String(post?.[1]?.body))).toMatchObject({
        skill_id: "skill-req",
      });
    });
  });
});
