import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { ProjectStudio } from "../features/tste/project-studio";
import { RequirementMapSection } from "../features/tste/requirement-map-panel";
import { buildRequirementMap } from "../features/tste/requirement-map";
import type { ProjectOverview } from "../lib/api/tste";
import overviewFive from "./fixtures/tste-overview-five.json";
import {
  cloneRun,
  mockFetch,
  renderWithClient,
  studioRoutes,
} from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/tste/projects",
  useSearchParams: () => new URLSearchParams(),
}));

const overview = (): ProjectOverview =>
  structuredClone(overviewFive) as unknown as ProjectOverview;

const MAP_TREE = { name: "プロジェクトから必要スキルまでの階層" };
const OPEN = { name: "要求能力マップを表示" };

afterEach(() => {
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
});

function keysOf(value: unknown): string[] {
  if (Array.isArray(value)) return value.flatMap(keysOf);
  if (value && typeof value === "object") {
    return Object.entries(value).flatMap(([k, v]) => [k, ...keysOf(v)]);
  }
  return [];
}

describe("buildRequirementMap", () => {
  it("copies each requirement exactly as the Role card states it", () => {
    const map = buildRequirementMap(overview());
    expect(map.projects).toHaveLength(1);
    const roles = map.projects[0]?.roles ?? [];
    expect(roles.map((r) => r.title)).toEqual([
      "顧客調整",
      "AI設計",
      "要件定義",
      "QA",
      "知識移転",
    ]);
    const ai = roles.find((r) => r.roleId === "role-ai-design");
    expect(ai?.skills).toEqual([
      {
        minEvidenceLevel: "L3",
        mustVerify: true,
        severity: "hard",
        skillId: "TEC-AIDESIGN",
      },
    ]);
    expect(ai?.allowsStretch).toBe(true);
    expect(ai?.reviewTouchpointsPerWeek).toBe(2);
    expect(ai?.hardRules.map((h) => h.requiresApproval)).toEqual([true]);
  });

  it("puts each task under its own Role with the titles of what it depends on", () => {
    const data = overview();
    const map = buildRequirementMap(data);
    const tasks = map.projects[0]?.roles.flatMap((r) =>
      r.tasks.map((t) => [r.roleId, t]),
    );
    expect(tasks).toHaveLength(data.tasks.length);
    for (const task of data.tasks) {
      const owner = map.projects[0]?.roles.find(
        (r) => r.roleId === task.roleId,
      );
      const view = owner?.tasks.find((t) => t.taskId === task.taskId);
      expect(view?.title).toBe(task.title);
      expect(view?.dependencies).toEqual(
        task.dependencyIds.map(
          (id) => data.tasks.find((t) => t.taskId === id)?.title,
        ),
      );
    }
    const review = map.projects[0]?.roles
      .flatMap((r) => r.tasks)
      .find((t) => t.taskId === "task-design-review");
    expect(review?.reviewerRoleTitle).toBe("AI設計");
  });

  it("falls back to the identifier when a dependency or reviewer is not in the data", () => {
    const data = overview();
    const task = data.tasks[1];
    if (!task) throw new Error("fixture has no second task");
    task.dependencyIds = ["task-missing"];
    task.reviewerRoleId = "role-missing";
    const view = buildRequirementMap(data)
      .projects[0]?.roles.flatMap((r) => r.tasks)
      .find((t) => t.taskId === task.taskId);
    expect(view?.dependencies).toEqual(["task-missing"]);
    expect(view?.reviewerRoleTitle).toBe("role-missing");
  });

  it("lists a skill as shared only when two or more Roles need it", () => {
    const data = overview();
    expect(buildRequirementMap(data).sharedSkills).toEqual([]);
    const qa = data.roles.find((r) => r.roleId === "role-qa");
    qa?.requiredSkills.push({
      minEvidenceLevel: "L2",
      mustVerify: false,
      severity: "soft",
      skillId: "TEC-AIDESIGN",
    });
    const shared = buildRequirementMap(data).sharedSkills;
    expect(shared).toHaveLength(1);
    expect(shared[0]?.skillId).toBe("TEC-AIDESIGN");
    expect(
      shared[0]?.needs.map((n) => [n.roleTitle, n.minEvidenceLevel]),
    ).toEqual([
      ["AI設計", "L3"],
      ["QA", "L2"],
    ]);
  });

  it("lists shared skills in a fixed order whatever order the Roles come in", () => {
    const data = overview();
    const need = (roleId: string, skillId: string) =>
      data.roles
        .find((r) => r.roleId === roleId)
        ?.requiredSkills.push({
          minEvidenceLevel: "L2",
          mustVerify: true,
          severity: "hard",
          skillId,
        });
    need("role-qa", "TEC-AIDESIGN");
    need("role-requirements", "ROL-QA");
    expect(
      buildRequirementMap(data).sharedSkills.map((s) => s.skillId),
    ).toEqual(["ROL-QA", "TEC-AIDESIGN"]);
  });

  it("keeps a project with no Roles and a Role with no tasks", () => {
    const data = overview();
    data.projects.push({
      ...data.projects[0]!,
      name: "空の案件",
      projectId: "p-empty",
    });
    data.tasks = [];
    const map = buildRequirementMap(data);
    expect(map.projects[1]?.roles).toEqual([]);
    expect(map.projects[0]?.roles.every((r) => r.tasks.length === 0)).toBe(
      true,
    );
  });

  it("does not change what it was given", () => {
    const data = overview();
    const before = JSON.stringify(data);
    buildRequirementMap(data);
    expect(JSON.stringify(data)).toBe(before);
  });

  it("has no person, evidence, score, rank or match field at all", () => {
    const forbidden =
      /person|people|evidence|score|rank|match|assignee|candidate|probability/i;
    // `minEvidenceLevel` is the level a Role asks for, not anyone's evidence.
    const names = keysOf(buildRequirementMap(overview())).filter(
      (k) => k !== "minEvidenceLevel",
    );
    expect(names.filter((k) => forbidden.test(k))).toEqual([]);
  });
});

describe("RequirementMapSection", () => {
  it("shows nothing when the feature is off", async () => {
    const fetchMock = mockFetch({
      "/api/people/me": new Response("{}", { status: 404 }),
      "/api/tste/features": { capabilityGraph: false },
    });
    renderWithClient(<RequirementMapSection overview={overview()} />);
    await waitFor(() =>
      expect(fetchMock.mock.calls.map(([u]) => String(u))).toContain(
        "/api/tste/features",
      ),
    );
    await new Promise((resolve) => setTimeout(resolve, 30));
    expect(screen.queryByText(/要求能力マップ/)).toBeNull();
  });

  it("shows nothing when the feature check fails", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
    renderWithClient(<RequirementMapSection overview={overview()} />);
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(screen.queryByText(/要求能力マップ/)).toBeNull();
  });

  it("is closed until opened, then shows the hierarchy and asks for nothing more", async () => {
    const fetchMock = mockFetch({
      "/api/people/me": new Response("{}", { status: 404 }),
      "/api/tste/features": { capabilityGraph: true },
    });
    renderWithClient(<RequirementMapSection overview={overview()} />);
    const open = await screen.findByRole("button", OPEN);
    expect(screen.queryByRole("list", MAP_TREE)).toBeNull();
    const before = fetchMock.mock.calls.length;
    fireEvent.click(open);
    const tree = within(await screen.findByRole("list", MAP_TREE));
    expect(tree.getByText("福祉AI導入PoV（架空）")).toBeInTheDocument();
    const skillRow = tree.getByText("TEC-AIDESIGN").closest("li");
    expect(skillRow?.textContent).toMatch(/必須・L3 以上・検証必須/);
    expect(
      tree.getByText(/絶対条件: 顧客環境へのアクセス承認が必要/),
    ).toBeInTheDocument();
    expect(tree.getByText("承認が必要")).toBeInTheDocument();
    expect(tree.getByText(/レビュー: AI設計/)).toBeInTheDocument();
    expect(fetchMock.mock.calls.length).toBe(before);
    expect(
      screen.getByRole("button", { name: "要求能力マップを閉じる" }),
    ).toHaveAttribute("aria-expanded", "true");
  });

  it("shows the kind of each node with a word and a shape, not colour alone", async () => {
    mockFetch({
      "/api/people/me": new Response("{}", { status: 404 }),
      "/api/tste/features": { capabilityGraph: true },
    });
    renderWithClient(<RequirementMapSection overview={overview()} />);
    fireEvent.click(await screen.findByRole("button", OPEN));
    const tree = within(await screen.findByRole("list", MAP_TREE));
    for (const word of ["プロジェクト", "Role", "スキル", "作業"]) {
      expect(tree.getAllByText(word, { exact: false }).length).toBeGreaterThan(
        0,
      );
    }
  });

  it("never names a person or offers a score, and says where to look for who can meet a need", async () => {
    mockFetch({
      "/api/people/me": new Response("{}", { status: 404 }),
      "/api/tste/features": { capabilityGraph: true },
    });
    const { container } = renderWithClient(
      <RequirementMapSection overview={overview()} />,
    );
    fireEvent.click(await screen.findByRole("button", OPEN));
    await screen.findByRole("list", MAP_TREE);
    expect(container.textContent).toMatch(/人は含まれません/);
    expect(container.textContent).toMatch(/根拠ネットワーク/);
    expect(container.textContent).not.toMatch(
      /おすすめ|適合度|相性|ランキング|スコア[:：]/,
    );
  });

  it("says a reference-only skill is a reference, and a task with no prerequisite names none", async () => {
    const data = overview();
    const customer = data.roles.find((r) => r.roleId === "role-customer");
    if (!customer) throw new Error("fixture has no customer Role");
    customer.requiredSkills[0] = {
      ...customer.requiredSkills[0]!,
      mustVerify: false,
      severity: "soft",
    };
    mockFetch({
      "/api/people/me": new Response("{}", { status: 404 }),
      "/api/tste/features": { capabilityGraph: true },
    });
    renderWithClient(<RequirementMapSection overview={data} />);
    fireEvent.click(await screen.findByRole("button", OPEN));
    const tree = within(await screen.findByRole("list", MAP_TREE));
    const soft = tree.getByText("ROL-CUSTCOORD").closest("li");
    expect(soft?.textContent).toMatch(/参考・L3 以上/);
    expect(soft?.textContent).not.toMatch(/検証必須/);
    const first = tree.getByText(/^アーキテクチャ設計/).closest("li");
    expect(first?.textContent).not.toMatch(/先行/);
    const review = tree.getByText(/^設計レビュー/).closest("li");
    expect(review?.textContent).toMatch(/先行: アーキテクチャ設計/);
  });

  it("lists skills that several Roles need", async () => {
    const data = overview();
    data.roles
      .find((r) => r.roleId === "role-qa")
      ?.requiredSkills.push({
        minEvidenceLevel: "L2",
        mustVerify: true,
        severity: "hard",
        skillId: "TEC-AIDESIGN",
      });
    mockFetch({
      "/api/people/me": new Response("{}", { status: 404 }),
      "/api/tste/features": { capabilityGraph: true },
    });
    renderWithClient(<RequirementMapSection overview={data} />);
    fireEvent.click(await screen.findByRole("button", OPEN));
    const shared = within(
      await screen.findByRole("list", {
        name: "複数の Role が必要とするスキル",
      }),
    );
    expect(shared.getByText("TEC-AIDESIGN")).toBeInTheDocument();
    expect(
      shared.getByText(/AI設計（L3 以上）、QA（L2 以上）/),
    ).toBeInTheDocument();
  });

  it("omits the shared-skills list when no skill is shared", async () => {
    mockFetch({
      "/api/people/me": new Response("{}", { status: 404 }),
      "/api/tste/features": { capabilityGraph: true },
    });
    renderWithClient(<RequirementMapSection overview={overview()} />);
    fireEvent.click(await screen.findByRole("button", OPEN));
    await screen.findByRole("list", MAP_TREE);
    expect(screen.queryByText("複数の Role が必要とするスキル")).toBeNull();
  });
});

describe("ProjectStudio with the requirement map", () => {
  it("offers the map when the feature is on, from the same overview", async () => {
    const fetchMock = mockFetch({
      ...studioRoutes(cloneRun()),
      "/api/tste/features": { capabilityGraph: true },
    });
    renderWithClient(<ProjectStudio />);
    await screen.findByRole("table", { name: /Role 条件/ });
    fireEvent.click(await screen.findByRole("button", OPEN));
    const tree = within(await screen.findByRole("list", MAP_TREE));
    expect(tree.getByText("福祉AI導入PoV（架空）")).toBeInTheDocument();
    const overviewCalls = fetchMock.mock.calls.filter(([u]) =>
      String(u).endsWith("/overview"),
    );
    expect(overviewCalls).toHaveLength(1);
  });

  it("does not offer the map when the feature is off", async () => {
    mockFetch({
      ...studioRoutes(cloneRun()),
      "/api/tste/features": { capabilityGraph: false },
    });
    renderWithClient(<ProjectStudio />);
    await screen.findByRole("table", { name: /Role 条件/ });
    await new Promise((resolve) => setTimeout(resolve, 30));
    expect(screen.queryByRole("button", OPEN)).toBeNull();
  });
});
