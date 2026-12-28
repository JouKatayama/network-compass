import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { CapabilityGraphSection } from "../features/tste/capability-graph-panel";
import { ScenarioStudio } from "../features/tste/scenario-studio";
import type { GraphProjection } from "../lib/api/tste";
import graphOpportunity from "./fixtures/tste-graph-opportunity.json";
import graphRealign from "./fixtures/tste-graph-realign.json";
import graphResilience from "./fixtures/tste-graph-resilience.json";
import graphSupport from "./fixtures/tste-graph-support.json";
import graphUnconfirmed from "./fixtures/tste-graph-unconfirmed.json";
import {
  cloneRun,
  mockFetch,
  renderWithClient,
  startExploring,
  studioRoutes,
} from "./tste-helpers";

const searchParams = vi.hoisted(() => ({ value: new URLSearchParams() }));
vi.mock("next/navigation", () => ({
  usePathname: () => "/tste/scenarios",
  useSearchParams: () => searchParams.value,
}));

const SUPPORT = graphSupport as unknown as GraphProjection;
const UNCONFIRMED = graphUnconfirmed as unknown as GraphProjection;
const REALIGN = graphRealign as unknown as GraphProjection;
const RESILIENCE = graphResilience as unknown as GraphProjection;
const OPPORTUNITY = graphOpportunity as unknown as GraphProjection;
const GRAPH_PATH = "/api/tste/scenarios/run-graph-test/capability-graph";
const TREE = { name: "プロジェクトから根拠までの階層" };

afterEach(() => {
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
  searchParams.value = new URLSearchParams();
});

function routes(extra: Record<string, unknown> = {}, on = true) {
  return {
    "/api/people/me": new Response("{}", { status: 404 }),
    "/api/tste/features": { capabilityGraph: on },
    [GRAPH_PATH]: SUPPORT,
    ...extra,
  };
}

function section() {
  return <CapabilityGraphSection runId="run-graph-test" scenarioId="S-1" />;
}

const asked = (fetchMock: ReturnType<typeof mockFetch>) =>
  fetchMock.mock.calls.map(([url]) => String(url));

async function openGraph(extra: Record<string, unknown> = {}) {
  const fetchMock = mockFetch(routes(extra));
  renderWithClient(section());
  fireEvent.click(
    await screen.findByRole("button", { name: "根拠ネットワークを表示" }),
  );
  return fetchMock;
}

async function tree() {
  return within(await screen.findByRole("list", TREE));
}

describe("CapabilityGraphSection — only when the feature is on", () => {
  it("shows nothing and asks for nothing else when the feature is off", async () => {
    const fetchMock = mockFetch(routes({}, false));
    renderWithClient(section());
    await waitFor(() =>
      expect(asked(fetchMock)).toContain("/api/tste/features"),
    );
    await new Promise((resolve) => setTimeout(resolve, 30));
    expect(screen.queryByText(/根拠ネットワーク/)).toBeNull();
    expect(
      asked(fetchMock).filter((u) => u.includes("capability-graph")),
    ).toEqual([]);
  });

  it("shows nothing when the feature check itself fails", async () => {
    mockFetch({ "/api/people/me": new Response("{}", { status: 404 }) });
    renderWithClient(section());
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(screen.queryByText(/根拠ネットワーク/)).toBeNull();
  });

  it("shows nothing when the feature check cannot reach the server at all", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
    renderWithClient(section());
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(screen.queryByText(/根拠ネットワーク/)).toBeNull();
  });

  it("asks for the graph only after the person opens it", async () => {
    const fetchMock = mockFetch(routes());
    renderWithClient(section());
    const open = await screen.findByRole("button", {
      name: "根拠ネットワークを表示",
    });
    expect(open).toHaveAttribute("aria-expanded", "false");
    expect(
      asked(fetchMock).filter((u) => u.includes("capability-graph")),
    ).toEqual([]);
    fireEvent.click(open);
    await screen.findByRole("list", TREE);
    expect(asked(fetchMock)).toContain(`${GRAPH_PATH}?scenarioId=S-1`);
  });

  it("can be closed again", async () => {
    await openGraph();
    await screen.findByRole("list", TREE);
    fireEvent.click(
      screen.getByRole("button", { name: "根拠ネットワークを閉じる" }),
    );
    expect(screen.queryByRole("list", TREE)).toBeNull();
  });
});

describe("CapabilityGraphSection — what it shows", () => {
  it("lays out project, roles, skills, evidence and support as a hierarchy", async () => {
    await openGraph();
    const view = await tree();
    expect(view.getByText("福祉AI導入PoV（架空）")).toBeInTheDocument();
    for (const title of ["顧客調整", "AI設計", "要件定義", "QA", "知識移転"]) {
      expect(view.getByText(title)).toBeInTheDocument();
    }
    expect(view.getAllByText("TEC-AIDESIGN").length).toBeGreaterThan(0);
    expect(view.getAllByText(/確認済みの最高水準/).length).toBeGreaterThan(0);
  });

  it("copies each skill's status from the judgement, in words and a symbol", async () => {
    await openGraph();
    const ai = (await screen.findByText("AI設計")).closest("li") as HTMLElement;
    const role = SUPPORT.roles.find((r) => r.title === "AI設計");
    expect(role?.skills[0]?.coverage).toBe("below_required");
    expect(within(ai).getByText(/水準未満/)).toBeInTheDocument();
    expect(within(ai).getByText(/承認待ち/)).toBeInTheDocument();
  });

  it("never shows an unanswered request as accepted", async () => {
    await openGraph();
    const view = await tree();
    expect(view.getByText(/承諾待ち（確定扱いにしない）/)).toBeInTheDocument();
    expect(view.queryByText(/承諾済み/)).toBeNull();
    expect(
      view.getByText(/Aさん（架空）の支援（レビュー・\d+(\.\d+)?h\/週）/),
    ).toBeInTheDocument();
  });

  it("explains that an unconfirmed item is a check to make, not a shortfall", async () => {
    await openGraph({ [GRAPH_PATH]: UNCONFIRMED });
    const view = await tree();
    expect(view.getAllByText("未確認").length).toBeGreaterThan(0);
    expect(
      view.getAllByText(
        /能力が足りないという意味ではなく、確認が必要という意味です/,
      ).length,
    ).toBeGreaterThan(0);
  });

  it("shows the source, date and expiry of evidence to the people allowed to see it", async () => {
    await openGraph();
    const view = await tree();
    expect(
      view.getAllByText(/確認日 \d{4}-\d{2}-\d{2}/).length,
    ).toBeGreaterThan(0);
    expect(view.getAllByText(/期限 \d{4}-\d{2}-\d{2}/).length).toBeGreaterThan(
      0,
    );
    expect(view.getAllByText(/出典: /).length).toBeGreaterThan(0);
  });

  it("explains the symbols and carries the versions and the synthetic warning", async () => {
    await openGraph();
    await screen.findByRole("list", TREE);
    expect(screen.getByLabelText("記号の見方")).toHaveTextContent(
      "プロジェクト",
    );
    expect(screen.getByText(/これは架空データであり/)).toBeInTheDocument();
    expect(screen.getByText(/投影 capgraph-2/)).toBeInTheDocument();
    expect(
      screen.getByText(new RegExp(`ルール ${SUPPORT.rulesVersion}`)),
    ).toBeInTheDocument();
  });

  it("uses no score, rank or compatibility words", async () => {
    await openGraph();
    await screen.findByRole("list", TREE);
    expect(document.body.textContent ?? "").not.toMatch(
      /スコア|ランキング|順位|相性|成功確率|★/,
    );
  });

  it("shows the assignee and no link between people", async () => {
    await openGraph();
    const view = await tree();
    expect(view.getAllByText(/さん（架空）/).length).toBeGreaterThan(0);
    expect(
      SUPPORT.edges.some(
        (e) => e.source.startsWith("person:") && e.target.startsWith("person:"),
      ),
    ).toBe(false);
  });
});

describe("CapabilityGraphSection — assets, working-style changes and stand-ins", () => {
  it("shows each reusable asset as exactly as usable as it is", async () => {
    await openGraph({ [GRAPH_PATH]: REALIGN });
    const view = await tree();
    expect(view.getByText(/再利用できる$/)).toBeInTheDocument();
    expect(
      view.getByText(/再利用の承認待ち（承認前は使えない）/),
    ).toBeInTheDocument();
    expect(
      view.getByText(/再利用の可否が未確認（確認前は使えない）/),
    ).toBeInTheDocument();
    const named = REALIGN.roles.flatMap((r) => r.assets.map((a) => a.name));
    expect(named.length).toBe(3);
    for (const name of named) expect(view.getByText(name)).toBeInTheDocument();
  });

  it("names no asset that may not be reused and says only how many there are", async () => {
    await openGraph({ [GRAPH_PATH]: REALIGN });
    await screen.findByRole("list", TREE);
    expect(
      screen.getByText(
        /再利用が許可されていない資産が 1 件あり、利用できません（名称や内容は表示しません）/,
      ),
    ).toBeInTheDocument();
    const text = document.body.textContent ?? "";
    expect(text).not.toContain("asset-restricted-proposal");
    expect(text).not.toContain("顧客X向け提案書");
  });

  it("shows working-style changes with their status and keeps the team as it is", async () => {
    await openGraph({ [GRAPH_PATH]: REALIGN });
    const view = await tree();
    expect(REALIGN.interventions.length).toBeGreaterThan(0);
    expect(view.getAllByText(/承認待ち/).length).toBeGreaterThan(0);
    const lines = view
      .getAllByText("見直し")
      .map((kind) => kind.closest("li") as HTMLElement);
    expect(lines).toHaveLength(REALIGN.interventions.length);
    for (const line of lines) expect(line).not.toHaveTextContent("確認済み");
    const people = REALIGN.nodes.filter((n) => n.type === "person");
    expect(people.length).toBe(5);
  });

  it("gives the expected changes as a direction and a hypothesis, never a number", async () => {
    await openGraph({ [GRAPH_PATH]: REALIGN });
    await screen.findByRole("list", TREE);
    const note = screen.getByText(
      /期待される変化（未検証の仮説。数値は示しません）/,
    );
    expect(note.textContent).toMatch(/改善する見込み/);
    expect(note.textContent).not.toMatch(/\d/);
  });

  it("shows stand-ins as proposals nobody has agreed to", async () => {
    await openGraph({ [GRAPH_PATH]: RESILIENCE });
    const view = await tree();
    const rows = view.getAllByText(/副担当（案）:/);
    expect(rows.length).toBe(
      RESILIENCE.roles.reduce((n, r) => n + r.backups.length, 0),
    );
    expect(view.getAllByText(/本人の合意はまだ取っていません/).length).toBe(
      rows.length,
    );
    expect(screen.getByText(/副担当は案にすぎません/)).toBeInTheDocument();
    const withBackup = RESILIENCE.roles.filter(
      (r) => r.backups.length > 0,
    ).length;
    expect(
      screen.getByText(
        new RegExp(
          `副担当の案がある Role ${withBackup} 件（全 ${RESILIENCE.roles.length} 件）`,
        ),
      ),
    ).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/\d+%/);
  });

  it("lets the person hide kinds of node, keeping project and roles, without asking again", async () => {
    const fetchMock = await openGraph({ [GRAPH_PATH]: RESILIENCE });
    const view = await tree();
    const before = asked(fetchMock).filter((u) =>
      u.includes("capability-graph"),
    ).length;
    const filter = screen.getByRole("group", { name: "表示する種類" });
    const roles = view.getAllByText("Role").length;
    expect(view.queryAllByText(/副担当（案）:/).length).toBeGreaterThan(0);
    fireEvent.click(within(filter).getByRole("checkbox", { name: /担当/ }));
    expect(view.queryAllByText(/副担当（案）:/)).toHaveLength(0);
    expect(view.getAllByText("Role")).toHaveLength(roles);
    const evidence = view.queryAllByText("根拠").length;
    expect(evidence).toBeGreaterThan(0);
    fireEvent.click(within(filter).getByRole("checkbox", { name: /スキル/ }));
    expect(view.queryAllByText("スキル")).toHaveLength(0);
    expect(view.queryAllByText("根拠")).toHaveLength(0);
    fireEvent.click(within(filter).getByRole("checkbox", { name: /スキル/ }));
    expect(view.getAllByText("根拠")).toHaveLength(evidence);
    const skills = view.getAllByText("スキル").length;
    fireEvent.click(within(filter).getByRole("checkbox", { name: /根拠/ }));
    expect(view.queryAllByText("根拠")).toHaveLength(0);
    expect(view.getAllByText("スキル")).toHaveLength(skills);
    expect(
      asked(fetchMock).filter((u) => u.includes("capability-graph")).length,
    ).toBe(before);
  });

  it("shows the evidence behind a stand-in the same way as for the main person", async () => {
    await openGraph({ [GRAPH_PATH]: RESILIENCE });
    const view = await tree();
    const withEvidence = RESILIENCE.roles
      .flatMap((r) => r.backups)
      .filter((b) => b.evidenceIds.length > 0);
    expect(withEvidence.length).toBeGreaterThan(0);
    const rows = view
      .getAllByText(/副担当（案）:/)
      .map((el) => el.closest("li") as HTMLElement);
    expect(
      rows.some((li) => within(li).queryAllByText(/の根拠/).length > 0),
    ).toBe(true);
  });

  it("counts the help from outside the team and the assets it relies on", async () => {
    await openGraph({ [GRAPH_PATH]: OPPORTUNITY });
    await screen.findByRole("list", TREE);
    expect(
      screen.getByText(/チーム外の支援 0 件・再利用できる資産 1 件/),
    ).toBeInTheDocument();
    expect(OPPORTUNITY.roles.flatMap((r) => r.assets).length).toBeGreaterThan(
      0,
    );
  });
});

describe("CapabilityGraphSection — errors", () => {
  it("shows a safe message when the role is refused", async () => {
    await openGraph({
      [GRAPH_PATH]: new Response(
        JSON.stringify({ error: { code: "TSTE_FORBIDDEN" } }),
        { status: 403 },
      ),
    });
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "このロールには、この操作は許可されていません。",
    );
  });

  it("shows a safe message when the graph cannot be loaded", async () => {
    await openGraph({ [GRAPH_PATH]: new Response("{}", { status: 500 }) });
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "根拠ネットワークを表示できませんでした。",
    );
  });
});

describe("ScenarioStudio — the section follows the feature switch", () => {
  async function studio(on: boolean) {
    const run = cloneRun();
    const fetchMock = mockFetch({
      ...studioRoutes(run),
      "/api/tste/features": { capabilityGraph: on },
    });
    renderWithClient(<ScenarioStudio />);
    await startExploring();
    await screen.findByRole("tab", { name: /Delivery \+ Growth/ });
    return fetchMock;
  }

  it("adds the section when the feature is on", async () => {
    await studio(true);
    expect(
      await screen.findByRole("heading", {
        name: "根拠ネットワーク（読み取り専用）",
      }),
    ).toBeInTheDocument();
  });

  it("leaves the screen exactly as before when the feature is off", async () => {
    const fetchMock = await studio(false);
    await waitFor(() =>
      expect(asked(fetchMock)).toContain("/api/tste/features"),
    );
    await new Promise((resolve) => setTimeout(resolve, 30));
    expect(screen.queryByText(/根拠ネットワーク/)).toBeNull();
  });
});
