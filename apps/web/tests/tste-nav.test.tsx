import {
  cleanup,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";

import TsteIndexPage from "../app/tste/page";
import { ProjectStudio } from "../features/tste/project-studio";
import { ReplanningStudio } from "../features/tste/replanning-studio";
import { ScenarioStudio } from "../features/tste/scenario-studio";
import { SCREENS_BY_ROLE, TsteNav, homeFor } from "../features/tste/tste-nav";
import type { TsteRole } from "../lib/api/tste";
import {
  cloneRun,
  mockFetch,
  renderWithClient,
  setRole,
  studioRoutes,
} from "./tste-helpers";

const replace = vi.hoisted(() => vi.fn());
vi.mock("next/navigation", () => ({
  usePathname: () => "/tste/scenarios",
  useRouter: () => ({ replace }),
  useSearchParams: () => new URLSearchParams(),
}));

afterEach(() => {
  window.sessionStorage.clear();
  replace.mockReset();
});

const LABELS: Record<string, string> = {
  audit: "監査ログ",
  capacity: "稼働の見通し",
  decisions: "決裁（Decision Log）",
  me: "自分の希望",
  overview: "Executive Overview",
  projects: "Project & Role",
  replanning: "再計画（What-if）",
  scenarios: "シナリオ比較",
};

function tabsFor(role: TsteRole) {
  setRole(role, role === "member" ? "p-a" : "");
  render(<TsteNav current={SCREENS_BY_ROLE[role][0] ?? "scenarios"} />);
  return within(screen.getByRole("navigation", { name: "チーム設計の画面" }))
    .getAllByRole("link")
    .map((a) => a.textContent);
}

describe("TsteNav — only the screens a role can use", () => {
  it.each([
    [
      "pl",
      [
        "scenarios",
        "replanning",
        "capacity",
        "decisions",
        "projects",
        "overview",
      ],
    ],
    [
      "staffing",
      [
        "scenarios",
        "replanning",
        "capacity",
        "decisions",
        "projects",
        "overview",
      ],
    ],
    ["member", ["me"]],
    ["tno_hr", ["projects", "overview"]],
    ["admin", ["audit"]],
  ] as const)("shows the right tabs to %s", (role, keys) => {
    expect(tabsFor(role)).toEqual(keys.map((k) => LABELS[k]));
  });

  it("never shows another role's screens", () => {
    const member = tabsFor("member");
    expect(member).not.toContain("シナリオ比較");
    cleanup();
    const pl = tabsFor("pl");
    expect(pl).not.toContain("監査ログ");
    expect(pl).not.toContain("自分の希望");
  });

  it("gives every role at least one screen", () => {
    for (const keys of Object.values(SCREENS_BY_ROLE))
      expect(keys.length).toBeGreaterThan(0);
  });
});

describe("TsteNav — opening a screen the role cannot use", () => {
  it("says so and links to a screen that role can use", () => {
    setRole("member", "p-a");
    render(<TsteNav current="scenarios" />);
    const note = screen.getByRole("note");
    expect(note).toHaveTextContent("「シナリオ比較」は、いまのロール");
    expect(note).toHaveTextContent("メンバー本人");
    expect(within(note).getByRole("link")).toHaveAttribute("href", "/tste/me");
  });

  it("says nothing when the role may use the screen", () => {
    setRole("pl");
    render(<TsteNav current="scenarios" />);
    expect(screen.queryByRole("note")).toBeNull();
  });

  it("marks the current screen", () => {
    setRole("pl");
    render(<TsteNav current="replanning" />);
    expect(
      screen.getByRole("link", { name: "再計画（What-if）" }),
    ).toHaveAttribute("aria-current", "page");
  });
});

describe("the /tste entrance", () => {
  it.each([
    ["pl", "/tste/scenarios"],
    ["staffing", "/tste/scenarios"],
    ["member", "/tste/me"],
    ["tno_hr", "/tste/projects"],
    ["admin", "/tste/audit"],
  ] as const)("sends %s to %s", async (role, href) => {
    setRole(role, role === "member" ? "p-a" : "");
    render(<TsteIndexPage />);
    await waitFor(() => expect(replace).toHaveBeenCalledWith(href));
    expect(homeFor(role)).toBe(href);
  });
});

describe("a screen the role cannot use does not ask the server", () => {
  const SERVER_SIDE = /\/(scenarios|overview|kpi|audit|decisions)(\?|$)/;

  it.each([
    ["scenarios", "member", <ScenarioStudio key="s" />],
    ["scenarios", "admin", <ScenarioStudio key="s" />],
    ["replanning", "member", <ReplanningStudio key="r" />],
    ["replanning", "tno_hr", <ReplanningStudio key="r" />],
    ["projects", "member", <ProjectStudio key="p" />],
    ["projects", "admin", <ProjectStudio key="p" />],
  ])("%s for %s", async (_screen, who, view) => {
    setRole(who, who === "member" ? "p-a" : "");
    const fetchMock = mockFetch({
      ...studioRoutes(cloneRun()),
      "/api/tste/audit": { events: [] },
    });
    renderWithClient(view);
    await screen.findByRole("note");
    await new Promise((resolve) => setTimeout(resolve, 50));
    const asked = fetchMock.mock.calls
      .map(([url]) => String(url))
      .filter((u) => SERVER_SIDE.test(u));
    expect(asked).toEqual([]);
  });

  it("still asks when the role may use the screen", async () => {
    setRole("tno_hr");
    const fetchMock = mockFetch(studioRoutes(cloneRun()));
    renderWithClient(<ProjectStudio />);
    await screen.findByRole("table", { name: /Role 条件/ });
    expect(
      fetchMock.mock.calls.some(([url]) => /\/overview/.test(String(url))),
    ).toBe(true);
  });
});
