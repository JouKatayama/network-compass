import { fireEvent, screen, within } from "@testing-library/react";

import { ScenarioStudio } from "../features/tste/scenario-studio";
import {
  cloneEdit,
  cloneRecompute,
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

async function open(extra: Record<string, unknown> = {}) {
  const run = cloneRun();
  const fetchMock = mockFetch({ ...studioRoutes(run), ...extra });
  renderWithClient(<ScenarioStudio />);
  await startExploring();
  await screen.findByRole("tab", { name: /Delivery \+ Growth/ });
  return { fetchMock, run };
}

describe("ScenarioStudio — changing conditions and editing", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    searchParams.value = new URLSearchParams();
  });

  it("re-computes with the chosen weights, required criteria, pins and exclusions", async () => {
    const { fetchMock, run } = await open({
      "*/recompute": cloneRecompute("settings"),
    });
    expect(screen.queryByRole("region", { name: /条件の変更/ })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "条件変更" }));
    const panel = screen.getByRole("region", { name: /条件の変更/ });
    fireEvent.click(within(panel).getByLabelText(/検証済みの Evidence のみ/));
    fireEvent.change(within(panel).getByLabelText("稼働の偏りを避ける"), {
      target: { value: "2.5" },
    });
    fireEvent.change(within(panel).getByLabelText("ピーク稼働率の上限"), {
      target: { value: "0.9" },
    });
    fireEvent.change(within(panel).getByLabelText("顧客調整を固定"), {
      target: { value: "p-c" },
    });
    fireEvent.click(within(panel).getByLabelText("Eさん（架空）"));
    fireEvent.click(
      within(panel).getByRole("button", { name: "この条件で再計算" }),
    );

    await screen.findByRole("region", { name: "前回との差分" });
    const call = fetchMock.mock.calls.find(([url]) =>
      String(url).endsWith("/recompute"),
    );
    expect(String(call?.[0])).toContain(run.runId);
    const body = JSON.parse(String(call?.[1]?.body));
    expect(body.policy).toMatchObject({
      loadWeight: 2.5,
      maxPeakUtilization: 0.9,
      verifiedOnly: true,
    });
    expect(body.pins).toEqual([{ personId: "p-c", roleId: "role-customer" }]);
    expect(body.exclusions).toEqual([{ personId: "p-e", roleId: null }]);
  });

  it("shows what changed per purpose after a recompute", async () => {
    await open({ "*/recompute": cloneRecompute("settings") });
    fireEvent.click(screen.getByRole("button", { name: "条件変更" }));
    fireEvent.click(screen.getByRole("button", { name: "この条件で再計算" }));
    const diff = await screen.findByRole("region", { name: "前回との差分" });
    expect(within(diff).getByText("Delivery")).toBeInTheDocument();
    expect(within(diff).getAllByText("変わった").length).toBeGreaterThan(0);
    expect(within(diff).getAllByText(/→/).length).toBeGreaterThan(0);
  });

  it("opens a stored run from the run parameter instead of generating a new one", async () => {
    const stored = cloneRun();
    searchParams.value = new URLSearchParams({ run: stored.runId });
    const fetchMock = mockFetch({
      ...studioRoutes(stored),
      [`/api/tste/scenarios/${stored.runId}`]: stored,
    });
    renderWithClient(<ScenarioStudio />);
    await screen.findByRole("tab", { name: /Delivery \+ Growth/ });
    const posts = fetchMock.mock.calls.filter(
      ([, init]) => init?.method === "POST",
    );
    expect(posts).toHaveLength(0);
  });

  it("checks a manual edit immediately and refuses to call a violation executable", async () => {
    const { fetchMock } = await open({ "*/evaluate-team": cloneEdit() });
    expect(screen.queryByRole("region", { name: /手動で編集/ })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "手動編集" }));
    const panel = screen.getByRole("region", { name: /手動で編集/ });
    expect(within(panel).getByText(/担当を変更すると/)).toBeInTheDocument();
    fireEvent.change(within(panel).getByLabelText("顧客調整の担当"), {
      target: { value: "p-a" },
    });

    expect(
      await within(panel).findByText(/実行可能な案として保存できません/),
    ).toBeInTheDocument();
    expect(
      within(panel).getByText("実行不可（必須条件の違反）"),
    ).toBeInTheDocument();
    expect(within(panel).getAllByText(/必須違反/).length).toBeGreaterThan(0);
    expect(within(panel).queryByText("全条件が確認済みです。")).toBeNull();
    const call = fetchMock.mock.calls.find(([url]) =>
      String(url).endsWith("/evaluate-team"),
    );
    const body = JSON.parse(String(call?.[1]?.body));
    expect(body.assignments).toContainEqual({
      isStretch: false,
      personId: "p-a",
      roleId: "role-customer",
    });
    expect(screen.queryByRole("button", { name: /確定|保存/ })).toBeNull();
  });

  it("restores the scenario's own team with the reset button", async () => {
    await open({ "*/evaluate-team": cloneEdit() });
    fireEvent.click(screen.getByRole("button", { name: "手動編集" }));
    const panel = screen.getByRole("region", { name: /手動で編集/ });
    const select = within(panel).getByLabelText(
      "顧客調整の担当",
    ) as HTMLSelectElement;
    const original = select.value;
    fireEvent.change(select, { target: { value: "p-c" } });
    expect(select.value).toBe("p-c");
    fireEvent.click(
      within(panel).getByRole("button", { name: "この案の構成に戻す" }),
    );
    expect(select.value).toBe(original);
    expect(within(panel).getByText(/担当を変更すると/)).toBeInTheDocument();
  });
});
