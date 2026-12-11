import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { ReplanningStudio } from "../features/tste/replanning-studio";
import {
  cloneRecompute,
  cloneRun,
  mockFetch,
  renderWithClient,
  studioRoutes,
} from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/tste/replanning",
  useSearchParams: () => new URLSearchParams(),
}));

async function open() {
  const fetchMock = mockFetch({
    ...studioRoutes(cloneRun()),
    "*/recompute": cloneRecompute("absent"),
  });
  renderWithClient(<ReplanningStudio />);
  await screen.findByLabelText("対象のメンバー");
  return fetchMock;
}

function chooseAbsent(personId: string) {
  fireEvent.change(screen.getByLabelText("対象のメンバー"), {
    target: { value: personId },
  });
}

describe("ReplanningStudio", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("keeps the recompute button disabled until the event is complete", async () => {
    await open();
    const button = screen.getByRole("button", { name: "この変更で再計算" });
    expect(button).toBeDisabled();
    chooseAbsent("p-a");
    expect(button).toBeEnabled();
  });

  it("shows the fields that belong to the chosen event only", async () => {
    await open();
    expect(screen.queryByLabelText("対象の Role")).toBeNull();
    fireEvent.change(screen.getByLabelText("起きたこと"), {
      target: { value: "demand_surge" },
    });
    expect(screen.getByLabelText("対象の Role")).toBeInTheDocument();
    expect(screen.getByLabelText("追加の稼働")).toBeInTheDocument();
    expect(screen.queryByLabelText("対象のメンバー")).toBeNull();
    fireEvent.change(screen.getByLabelText("起きたこと"), {
      target: { value: "location_change" },
    });
    expect(screen.getByLabelText("新しい勤務地")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("起きたこと"), {
      target: { value: "coordination_issue" },
    });
    expect(
      screen.getByRole("button", { name: "この変更で再計算" }),
    ).toBeEnabled();
  });

  it("requires every field of a demand surge before it can be sent", async () => {
    await open();
    fireEvent.change(screen.getByLabelText("起きたこと"), {
      target: { value: "demand_surge" },
    });
    const button = screen.getByRole("button", { name: "この変更で再計算" });
    expect(button).toBeDisabled();
    fireEvent.change(screen.getByLabelText("対象の Role"), {
      target: { value: "role-qa" },
    });
    expect(button).toBeDisabled();
    fireEvent.change(screen.getByLabelText("追加の稼働"), {
      target: { value: "8" },
    });
    expect(button).toBeEnabled();
  });

  it("sends the event and shows the affected role, missing cover and review needs", async () => {
    const fetchMock = await open();
    chooseAbsent("p-a");
    fireEvent.click(screen.getByRole("button", { name: "この変更で再計算" }));

    const impact = await screen.findByRole("region", {
      name: "現行チームへの影響",
    });
    const call = fetchMock.mock.calls.find(([url]) =>
      String(url).endsWith("/recompute"),
    );
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({
      events: [{ eventType: "member_unavailable", personId: "p-a" }],
    });
    expect(within(impact).getByText(/影響を受ける Role:/)).toHaveTextContent(
      "AI設計",
    );
    expect(impact).toHaveTextContent(/変更前:\s*承認待ち/);
    expect(impact).toHaveTextContent(/変更後:\s*実行不可/);
    expect(within(impact).getAllByText(/必須違反/).length).toBeGreaterThan(0);

    const cover = screen.getByRole("region", {
      name: "代替の支援と追加で必要なこと",
    });
    expect(within(cover).getByText("カバーできていない点")).toBeInTheDocument();
    expect(within(cover).getByText(/TEC-AIDESIGN/)).toBeInTheDocument();
    expect(within(cover).getAllByText("承諾が必要").length).toBeGreaterThan(0);
    expect(
      within(cover).getByText(/承諾を得るまで確定した工数には数えません/),
    ).toBeInTheDocument();
  });

  it("lists what was applied and links the result to the scenario screen", async () => {
    await open();
    chooseAbsent("p-a");
    fireEvent.click(screen.getByRole("button", { name: "この変更で再計算" }));
    await screen.findByRole("region", { name: "現行チームへの影響" });
    expect(screen.getByText("適用済みの変更:").parentElement).toHaveTextContent(
      "が不在",
    );
    const link = screen.getByRole("link", {
      name: "この結果をシナリオ比較画面で開く",
    });
    expect(link.getAttribute("href")).toMatch(/^\/tste\/scenarios\?run=run-/);
    expect(
      screen.getByRole("region", { name: "シナリオの変化（変更前 → 変更後）" }),
    ).toBeInTheDocument();
  });

  it("resets to the original plan", async () => {
    await open();
    chooseAbsent("p-a");
    fireEvent.click(screen.getByRole("button", { name: "この変更で再計算" }));
    await screen.findByRole("region", { name: "現行チームへの影響" });
    fireEvent.click(
      screen.getByRole("button", { name: "変更を取り消して最初から" }),
    );
    await waitFor(() =>
      expect(
        screen.queryByRole("region", { name: "現行チームへの影響" }),
      ).toBeNull(),
    );
    expect(screen.queryByText("適用済みの変更:")).toBeNull();
  });

  it("explains that nothing is changed or confirmed", async () => {
    await open();
    expect(
      screen.getByText(/配置の変更や確定は行いません/),
    ).toBeInTheDocument();
    expect(screen.getByText(/Shadow Mode/)).toBeInTheDocument();
  });

  it("shows a safe error when the recompute fails", async () => {
    mockFetch({
      ...studioRoutes(cloneRun()),
      "*/recompute": new Response("{}", { status: 422 }),
    });
    renderWithClient(<ReplanningStudio />);
    await screen.findByLabelText("対象のメンバー");
    chooseAbsent("p-a");
    fireEvent.click(screen.getByRole("button", { name: "この変更で再計算" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "入力内容を確認してください",
    );
  });
});
