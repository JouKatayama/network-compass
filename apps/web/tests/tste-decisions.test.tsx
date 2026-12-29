import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { AuditView } from "../features/tste/audit-view";
import { DecisionWorkspace } from "../features/tste/decision-workspace";
import {
  cloneAudit,
  cloneDecisionRun,
  cloneDecisions,
  mockFetch,
  renderWithClient,
  setRole,
} from "./tste-helpers";

const search = vi.hoisted(() => ({ value: new URLSearchParams() }));
vi.mock("next/navigation", () => ({
  usePathname: () => "/tste/decisions",
  useSearchParams: () => search.value,
}));

const run = cloneDecisionRun();
const RUN = `/api/tste/scenarios/${run.runId}`;

function routes(extra: Record<string, unknown> = {}) {
  let decisions = cloneDecisions();
  return {
    "/api/people/me": new Response("{}", { status: 404 }),
    [`${RUN}/decisions`]: (init?: RequestInit) => {
      if (init?.method === "POST") {
        const body = JSON.parse(String(init.body));
        const created = structuredClone(decisions[0]!);
        created.decision.kind = body.kind;
        created.decision.rationale = body.rationale;
        decisions = [...decisions, created];
        return created;
      }
      return { decisions };
    },
    [RUN]: run,
    ...extra,
  };
}

async function open(
  extra: Record<string, unknown> = {},
  query = `run=${run.runId}`,
) {
  search.value = new URLSearchParams(query);
  const fetchMock = mockFetch(routes(extra));
  renderWithClient(<DecisionWorkspace />);
  return fetchMock;
}

afterEach(() => {
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
  search.value = new URLSearchParams();
});

describe("DecisionWorkspace", () => {
  it("asks for a run when none is given", async () => {
    search.value = new URLSearchParams();
    mockFetch(routes());
    renderWithClient(<DecisionWorkspace />);
    expect(
      await screen.findByText(/判断を記録する案を選んでください/),
    ).toBeInTheDocument();
  });

  it("shows the recorded decisions with who, when, why and what is still pending", async () => {
    await open();
    const log = await screen.findByRole("region", { name: "判断の履歴" });
    const items = within(log)
      .getAllByRole("listitem", { name: "" })
      .filter((li) => li.classList.contains("tste-decision"));
    expect(items).toHaveLength(2);
    expect(items[0]).toHaveTextContent("保留");
    expect(items[0]).toHaveTextContent("顧客要件の確認待ち");
    expect(items[1]).toHaveTextContent("推薦");
    expect(items[1]).toHaveTextContent("確認待ち");
    expect(items[1]).toHaveTextContent(/PL（pl-1）/);
    expect(log).toHaveTextContent(
      "この記録は人事・Staffing システムへ反映されません",
    );
  });

  it("shows the Override diff and the unresolved conditions at decision time", async () => {
    await open();
    const log = await screen.findByRole("region", { name: "判断の履歴" });
    expect(
      within(log).getByText("AI の案からの変更（Override）"),
    ).toBeInTheDocument();
    expect(log).toHaveTextContent(/知識移転: Bさん（架空） → Eさん（架空）/);
    expect(
      within(log).getByText(/判断時点で未解決だった条件/),
    ).toBeInTheDocument();
  });

  it("shows each required confirmation with a state, never colour alone", async () => {
    await open();
    const slots = await screen.findByRole("list", { name: "必要な確認" });
    const rows = within(slots).getAllByRole("listitem");
    expect(rows).toHaveLength(6);
    expect(rows[0]).toHaveTextContent("PL");
    expect(rows[0]).toHaveTextContent("✓");
    expect(rows[0]).toHaveTextContent("確認済み");
    expect(rows[1]).toHaveTextContent("Staffing");
    expect(rows[1]).toHaveTextContent("◌");
    expect(rows[1]).toHaveTextContent("確認待ち");
    expect(rows[3]).toHaveTextContent("本人: Cさん（架空）");
  });

  it("offers confirm buttons only on the slot this role may answer", async () => {
    setRole("staffing", "s-1");
    await open();
    const slots = await screen.findByRole("list", { name: "必要な確認" });
    const rows = within(slots).getAllByRole("listitem");
    expect(
      within(rows[1]!).getByRole("button", { name: "確認する" }),
    ).toBeInTheDocument();
    expect(within(rows[0]!).queryByRole("button")).toBeNull();
    expect(within(rows[3]!).queryByRole("button")).toBeNull();
  });

  it("lets a member answer only their own slot", async () => {
    setRole("member", "p-c");
    await open();
    const rows = within(
      await screen.findByRole("list", { name: "必要な確認" }),
    ).getAllByRole("listitem");
    const mine = rows.find((li) => li.textContent?.includes("本人: Cさん"));
    const others = rows.filter(
      (li) => !li.textContent?.includes("本人: Cさん"),
    );
    expect(within(mine!).getAllByRole("button")).toHaveLength(2);
    for (const row of others)
      expect(within(row).queryByRole("button")).toBeNull();
  });

  it("says an answered slot can be answered again and the last answer is kept (FR-TSTE-09.12)", async () => {
    setRole("pl", "pl-1");
    await open();
    const rows = within(
      await screen.findByRole("list", { name: "必要な確認" }),
    ).getAllByRole("listitem");
    expect(rows[0]).toHaveTextContent("確認済み");
    expect(
      within(rows[0]!).getByTestId("tste-slot-reanswer"),
    ).toHaveTextContent("最後の答えが記録になります");
    for (const row of rows.filter((r) => r.textContent?.includes("確認待ち")))
      expect(within(row).queryByTestId("tste-slot-reanswer")).toBeNull();
  });

  it("sends the confirmation with the chosen response", async () => {
    setRole("staffing", "s-1");
    const confirm = vi.fn(() => cloneDecisions()[1]);
    const fetchMock = await open({ "*/confirmations": confirm });
    const slots = await screen.findByRole("list", { name: "必要な確認" });
    fireEvent.click(
      within(within(slots).getAllByRole("listitem")[1]!).getByRole("button", {
        name: "辞退する",
      }),
    );
    await waitFor(() => expect(confirm).toHaveBeenCalled());
    const call = fetchMock.mock.calls.find(([url]) =>
      String(url).endsWith("/confirmations"),
    );
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({
      response: "decline",
      slot: "staffing",
    });
  });

  it("says the evaluation at decision time is the run's, not later answers (FR-TSTE-09.9)", async () => {
    await open();
    const form = await screen.findByRole("region", { name: "判断を記録する" });
    expect(within(form).getByTestId("tste-dw-as-of-run")).toHaveTextContent(
      "この試算を作ったときのデータで行います",
    );
    expect(within(form).getByTestId("tste-dw-as-of-run")).toHaveTextContent(
      "試算の後に承諾された支援",
    );
  });

  it("records a plain recommendation without needing a reason", async () => {
    const fetchMock = await open();
    const form = await screen.findByRole("region", { name: "判断を記録する" });
    const button = within(form).getByRole("button", { name: "推薦を記録" });
    expect(button).toBeEnabled();
    fireEvent.click(button);
    await waitFor(() => {
      const post = fetchMock.mock.calls.find(
        ([url, init]) =>
          String(url).endsWith("/decisions") && init?.method === "POST",
      );
      const body = JSON.parse(String(post?.[1]?.body));
      expect(body).toMatchObject({ assignments: null, kind: "recommend" });
      expect(body.scenarioId).toBe(run.run.scenarios[0]?.scenarioId);
    });
  });

  it("requires a reason for hold, reject and change requests", async () => {
    await open({}, `run=${run.runId}&kind=hold`);
    const form = await screen.findByRole("region", { name: "判断を記録する" });
    const button = within(form).getByRole("button", { name: "保留を記録" });
    expect(button).toBeDisabled();
    expect(
      within(form).getByText("理由を入力すると記録できます。"),
    ).toBeInTheDocument();
    fireEvent.change(within(form).getByLabelText("判断の理由"), {
      target: { value: "確認待ち" },
    });
    expect(button).toBeEnabled();
  });

  it("treats a changed team as an Override that needs a reason and sends the edited team", async () => {
    const fetchMock = await open();
    const form = await screen.findByRole("region", { name: "判断を記録する" });
    const select = within(form).getByLabelText(
      "知識移転の担当（推薦）",
    ) as HTMLSelectElement;
    const before = select.value;
    fireEvent.change(select, {
      target: { value: before === "p-e" ? "p-d" : "p-e" },
    });
    expect(within(form).getByText(/AI の案から 1 件変更/)).toBeInTheDocument();
    const button = within(form).getByRole("button", {
      name: "Override として記録",
    });
    expect(button).toBeDisabled();
    fireEvent.change(within(form).getByLabelText("判断の理由"), {
      target: { value: "育成を優先" },
    });
    fireEvent.click(button);
    await waitFor(() => {
      const post = fetchMock.mock.calls.find(
        ([url, init]) =>
          String(url).endsWith("/decisions") && init?.method === "POST",
      );
      const body = JSON.parse(String(post?.[1]?.body));
      expect(body.rationale).toBe("育成を優先");
      expect(body.assignments).toContainEqual({
        isStretch: false,
        personId: before === "p-e" ? "p-d" : "p-e",
        roleId: "role-knowledge",
      });
    });
  });

  it("explains a refused recommendation without echoing server detail", async () => {
    const blocked = new Response(
      JSON.stringify({
        error: { code: "TSTE_DECISION_BLOCKED", message: "internal-detail" },
      }),
      {
        status: 422,
      },
    );
    const extra = routes();
    extra[`${RUN}/decisions`] = (init?: RequestInit) =>
      init?.method === "POST" ? blocked : { decisions: [] };
    search.value = new URLSearchParams(`run=${run.runId}`);
    mockFetch(extra);
    renderWithClient(<DecisionWorkspace />);
    const form = await screen.findByRole("region", { name: "判断を記録する" });
    fireEvent.click(within(form).getByRole("button", { name: "推薦を記録" }));
    const alert = await within(form).findByRole("alert");
    expect(alert).toHaveTextContent(
      "必須条件を満たさない構成のため、推薦として記録できません",
    );
    expect(alert).not.toHaveTextContent("internal-detail");
  });

  it("warns against writing personal circumstances in the rationale", async () => {
    await open();
    const form = await screen.findByRole("region", { name: "判断を記録する" });
    expect(form).toHaveTextContent(
      /健康・家庭の事情、面談や相談の内容、性格や感情についての推測は書かないでください/,
    );
    expect(form).toHaveTextContent("監査ログには保存されません");
  });

  it.each(["member", "tno_hr", "admin"])(
    "hides the form from the %s role",
    async (name) => {
      setRole(name);
      await open();
      const form = await screen.findByRole("region", {
        name: "判断を記録する",
      });
      expect(
        within(form).getByText(/このロールは判断を記録できません/),
      ).toBeInTheDocument();
      expect(within(form).queryByRole("button", { name: /記録/ })).toBeNull();
    },
  );

  it("tells a role without access that the decisions cannot be shown", async () => {
    setRole("member");
    search.value = new URLSearchParams(`run=${run.runId}`);
    mockFetch({
      "/api/people/me": new Response("{}", { status: 404 }),
      [RUN]: new Response(
        JSON.stringify({ error: { code: "TSTE_FORBIDDEN" } }),
        { status: 403 },
      ),
      [`${RUN}/decisions`]: new Response(
        JSON.stringify({ error: { code: "TSTE_FORBIDDEN" } }),
        { status: 403 },
      ),
    });
    renderWithClient(<DecisionWorkspace />);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "このロールには、この操作は許可されていません",
    );
  });

  it("never offers a way to confirm a placement", async () => {
    await open();
    await screen.findByRole("region", { name: "判断の履歴" });
    const names = screen.getAllByRole("button").map((b) => b.textContent ?? "");
    expect(names.join("|")).not.toMatch(
      /配置を確定|配置確定|アサイン|反映する/,
    );
  });
});

describe("AuditView", () => {
  it("lists events newest first with denied attempts clearly marked", async () => {
    mockFetch({
      "/api/people/me": new Response("{}", { status: 404 }),
      "/api/tste/audit": { events: cloneAudit() },
    });
    setRole("admin");
    renderWithClient(<AuditView />);
    const table = await screen.findByRole("table", { name: /監査イベント/ });
    const rows = within(table).getAllByRole("row").slice(1);
    expect(rows).toHaveLength(cloneAudit().length);
    const denied = rows.filter((r) => r.textContent?.includes("拒否"));
    expect(denied.length).toBeGreaterThan(0);
    expect(denied[0]).toHaveTextContent("✕");
    expect(denied[0]).toHaveTextContent("メンバー本人");
    expect(denied[0]).toHaveTextContent("p-c");
    expect(rows.some((r) => r.textContent?.includes("許可"))).toBe(true);
  });

  it("states that free text is never stored", async () => {
    mockFetch({
      "/api/people/me": new Response("{}", { status: 404 }),
      "/api/tste/audit": { events: [] },
    });
    renderWithClient(<AuditView />);
    expect(
      await screen.findByText(
        /自由記述（判断の理由など）はここには保存されません/,
      ),
    ).toBeInTheDocument();
  });

  it("refuses non-admin roles with an explanation", async () => {
    setRole("pl");
    mockFetch({
      "/api/people/me": new Response("{}", { status: 404 }),
      "/api/tste/audit": new Response(
        JSON.stringify({ error: { code: "TSTE_FORBIDDEN" } }),
        { status: 403 },
      ),
    });
    renderWithClient(<AuditView />);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "このロールには、この操作は許可されていません",
    );
  });
});
