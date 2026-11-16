import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { ProjectStudio } from "../features/tste/project-studio";
import {
  cloneRun,
  mockFetch,
  renderWithClient,
  setRole,
  studioRoutes,
} from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/tste/projects",
  useSearchParams: () => new URLSearchParams(),
}));

describe("ProjectStudio", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    window.sessionStorage.clear();
  });

  it("lists roles with required Evidence level, hard rules and approval flags", async () => {
    mockFetch(studioRoutes(cloneRun()));
    renderWithClient(<ProjectStudio />);
    const table = await screen.findByRole("table", { name: /Role 条件/ });
    const aiRow = within(table).getByRole("row", { name: /AI設計/ });
    expect(within(aiRow).getByText("TEC-AIDESIGN")).toBeInTheDocument();
    expect(
      within(aiRow).getByText(/L3 以上・検証必須・必須条件/),
    ).toBeInTheDocument();
    expect(within(aiRow).getByText("承認が必要")).toBeInTheDocument();
    expect(within(aiRow).getByText("Stretch 可")).toBeInTheDocument();
    const knowledge = within(table).getByRole("row", { name: /知識移転/ });
    expect(within(knowledge).getByText("任意 Role")).toBeInTheDocument();
  });

  it("offers exports that exclude personal preferences", async () => {
    mockFetch(studioRoutes(cloneRun()));
    renderWithClient(<ProjectStudio />);
    await screen.findByRole("table", { name: /Role 条件/ });
    const group = screen.getByRole("group", { name: "書き出し" });
    expect(
      within(group)
        .getAllByRole("button")
        .map((b) => b.textContent),
    ).toEqual(["JSON（案件・Role・人材）", "Role 条件 CSV", "Evidence CSV"]);
    expect(
      screen.getByText(/本人が公開した希望.*含まれません/),
    ).toBeInTheDocument();
  });

  it("downloads through fetch so the selected role is sent", async () => {
    setRole("staffing", "s-1");
    const fetchMock = mockFetch({
      ...studioRoutes(cloneRun()),
      "*/export": new Response("role_id,project_id", {
        headers: {
          "content-disposition": 'attachment; filename="demo-five-roles.csv"',
        },
      }),
    });
    const click = vi
      .spyOn(HTMLAnchorElement.prototype, "click")
      .mockImplementation(() => {});
    const createUrl = vi.fn(() => "blob:x");
    vi.stubGlobal(
      "URL",
      Object.assign(URL, {
        createObjectURL: createUrl,
        revokeObjectURL: vi.fn(),
      }),
    );
    renderWithClient(<ProjectStudio />);
    await screen.findByRole("table", { name: /Role 条件/ });
    fireEvent.click(screen.getByRole("button", { name: "Role 条件 CSV" }));
    await waitFor(() => expect(click).toHaveBeenCalled());
    expect(createUrl).toHaveBeenCalled();
    expect(click.mock.contexts[0]).toHaveProperty(
      "download",
      "demo-five-roles.csv",
    );
    const call = fetchMock.mock.calls.find(([url]) =>
      String(url).includes("/export"),
    );
    expect(String(call?.[0])).toContain("format=roles_csv");
    expect(call?.[1]?.headers).toMatchObject({
      "X-TSTE-Actor": "s-1",
      "X-TSTE-Role": "staffing",
    });
  });

  it("explains when the role may not export", async () => {
    setRole("tno_hr");
    mockFetch({
      ...studioRoutes(cloneRun()),
      "*/export": new Response(
        JSON.stringify({ error: { code: "TSTE_FORBIDDEN" } }),
        {
          status: 403,
        },
      ),
    });
    renderWithClient(<ProjectStudio />);
    await screen.findByRole("table", { name: /Role 条件/ });
    fireEvent.click(screen.getByRole("button", { name: "Role 条件 CSV" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "このロールには、この操作は許可されていません",
    );
  });

  it("states honestly what can and cannot be edited", async () => {
    mockFetch(studioRoutes(cloneRun()));
    renderWithClient(<ProjectStudio />);
    expect(
      await screen.findByText(
        /編集できます（新しい Role の追加と取り込みは未対応です）/,
      ),
    ).toBeInTheDocument();
    expect(screen.queryByText(/今後のチケットで提供します/)).toBeNull();
  });

  it("shows task dependencies and reviewers", async () => {
    mockFetch(studioRoutes(cloneRun()));
    renderWithClient(<ProjectStudio />);
    const section = await screen.findByRole("region", {
      name: "タスクの依存関係",
    });
    expect(within(section).getByText(/設計レビュー/)).toBeInTheDocument();
    expect(
      within(section).getAllByText(/先行: アーキテクチャ設計/).length,
    ).toBeGreaterThan(0);
  });

  it("shows an error when the overview cannot be loaded", async () => {
    mockFetch({
      "/api/people/me": new Response("{}", { status: 404 }),
      "/api/tste/datasets/demo-five/overview": new Response("{}", {
        status: 500,
      }),
      "/api/tste/datasets": {
        datasets: studioRoutes(cloneRun())["/api/tste/datasets"].datasets,
      },
    });
    renderWithClient(<ProjectStudio />);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "読み込みに失敗しました",
    );
  });
});
