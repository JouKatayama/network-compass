import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";

import { SettingsView } from "../features/settings/settings-view";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/settings",
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

const ME = {
  displayName: "Test Person",
  location: null,
  personId: "00000000-0000-0000-0000-000000000001",
  role: null,
};

const VIEWER = {
  viewedAt: new Date().toISOString(),
  viewer: {
    avatarUrl: null,
    displayName: "Viewer Person",
    location: null,
    organization: null,
    personId: "00000000-0000-0000-0000-000000000002",
    role: null,
  },
};

function world(initial: boolean) {
  const state = { enabled: initial };
  const fetchMock = mockFetch({
    "/api/me/profile-view-sharing": (init?: RequestInit) => {
      if (init?.method === "PUT")
        state.enabled = JSON.parse(String(init.body)).enabled;
      return { enabled: state.enabled };
    },
    "/api/me/profile-views": () => ({
      sharingEnabled: state.enabled,
      viewers: state.enabled ? [VIEWER] : [],
      windowDays: 30,
    }),
    "/api/me/skills": { skills: [] },
    "/api/people/me": ME,
    "/api/skills": { skills: [] },
  });
  return { fetchMock, state };
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const checkbox = () =>
  screen.findByRole("checkbox", {
    name: /プロフィールの閲覧を、お互いに見えるようにする/,
  });

describe("Settings — profile views are opt-in, and only between people who both agreed", () => {
  it("starts off, records nothing and says so", async () => {
    world(false);
    renderWithClient(<SettingsView />);
    expect(await checkbox()).not.toBeChecked();
    expect(
      await screen.findByText(
        "オフです。閲覧は、あなたからも相手からも記録されません。",
      ),
    ).toBeInTheDocument();
    expect(screen.queryByText("Viewer Person")).toBeNull();
  });

  it("warns, before turning it off, that every view is erased", async () => {
    world(true);
    renderWithClient(<SettingsView />);
    await checkbox();
    expect(
      screen.getByText(
        "オフにすると、これまでの閲覧の記録は、あなたが見たものも、見られたものも、すべて消えます。",
      ),
    ).toBeInTheDocument();
  });

  it("turns on, shows who viewed, and turns off again", async () => {
    const { fetchMock, state } = world(false);
    renderWithClient(<SettingsView />);
    fireEvent.click(await checkbox());
    await waitFor(() => expect(state.enabled).toBe(true));
    expect(await screen.findByText("Viewer Person")).toBeInTheDocument();
    fireEvent.click(await checkbox());
    await waitFor(() => expect(state.enabled).toBe(false));
    await waitFor(() => expect(screen.queryByText("Viewer Person")).toBeNull());
    const puts = fetchMock.mock.calls.filter(
      ([, init]) => init?.method === "PUT",
    );
    expect(puts.map(([, init]) => JSON.parse(String(init?.body)))).toEqual([
      { enabled: true },
      { enabled: false },
    ]);
  });

  it("says so, and stays as it was, when the change cannot be saved", async () => {
    mockFetch({
      "/api/me/profile-view-sharing": new Response("{}", { status: 500 }),
      "/api/me/profile-views": {
        sharingEnabled: false,
        viewers: [],
        windowDays: 30,
      },
      "/api/me/skills": { skills: [] },
      "/api/people/me": ME,
      "/api/skills": { skills: [] },
    });
    renderWithClient(<SettingsView />);
    fireEvent.click(await checkbox());
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "設定を変更できませんでした。",
    );
    expect(await checkbox()).not.toBeChecked();
  });
});
