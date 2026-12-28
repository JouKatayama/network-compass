import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import realignRun from "./fixtures/tste-run-realign.json";
import type { StoredRun } from "../lib/api/tste";
import { ReplanningStudio } from "../features/tste/replanning-studio";
import { ScenarioStudio } from "../features/tste/scenario-studio";
import {
  cloneRecompute,
  cloneRun,
  mockFetch,
  renderWithClient,
  startExploring,
  studioRoutes,
} from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/tste/replanning",
  useSearchParams: () => new URLSearchParams(),
}));

async function openReplanning() {
  const fetchMock = mockFetch({
    ...studioRoutes(cloneRun()),
    "*/recompute": cloneRecompute("absent"),
  });
  renderWithClient(<ReplanningStudio />);
  await screen.findByLabelText("対象のメンバー");
  return fetchMock;
}

function choose(eventType: string) {
  fireEvent.change(screen.getByLabelText("起きたこと"), {
    target: { value: eventType },
  });
}

function sentEvent(fetchMock: ReturnType<typeof mockFetch>) {
  const call = fetchMock.mock.calls.find(([url]) =>
    String(url).endsWith("/recompute"),
  );
  return JSON.parse(String(call?.[1]?.body)).events[0];
}

const send = () =>
  fireEvent.click(screen.getByRole("button", { name: "この変更で再計算" }));

afterEach(() => vi.unstubAllGlobals());

describe("What-if: reviewer_unavailable", () => {
  it("needs a person and sends only that", async () => {
    const fetchMock = await openReplanning();
    choose("reviewer_unavailable");
    expect(
      screen.getByRole("button", { name: "この変更で再計算" }),
    ).toBeDisabled();
    fireEvent.change(screen.getByLabelText("対象のメンバー"), {
      target: { value: "p-a" },
    });
    send();
    await screen.findByRole("region", { name: "現行チームへの影響" });
    expect(sentEvent(fetchMock)).toEqual({
      eventType: "reviewer_unavailable",
      personId: "p-a",
    });
  });
});

describe("What-if: skill_evidence_stale", () => {
  it("needs a person and at least one skill, and says it is not a lack of ability", async () => {
    const fetchMock = await openReplanning();
    choose("skill_evidence_stale");
    const button = screen.getByRole("button", { name: "この変更で再計算" });
    fireEvent.change(screen.getByLabelText("対象のメンバー"), {
      target: { value: "p-a" },
    });
    expect(button).toBeDisabled();
    const skills = screen.getByRole("group", {
      name: "根拠が期限切れになったスキル",
    });
    expect(skills).toHaveTextContent("能力が足りないという意味ではありません");
    fireEvent.click(within(skills).getByLabelText("TEC-AIDESIGN"));
    expect(button).toBeEnabled();
    send();
    await screen.findByRole("region", { name: "現行チームへの影響" });
    expect(sentEvent(fetchMock)).toEqual({
      eventType: "skill_evidence_stale",
      personId: "p-a",
      skillIds: ["TEC-AIDESIGN"],
    });
  });
});

describe("What-if: synchronous_window", () => {
  it("applies to everyone unless a person is chosen", async () => {
    const fetchMock = await openReplanning();
    choose("synchronous_window");
    fireEvent.change(screen.getByLabelText("開始"), {
      target: { value: "13" },
    });
    fireEvent.change(screen.getByLabelText("終了"), {
      target: { value: "15" },
    });
    send();
    await screen.findByRole("region", { name: "現行チームへの影響" });
    expect(sentEvent(fetchMock)).toEqual({
      coreHoursEnd: 15,
      coreHoursStart: 13,
      eventType: "synchronous_window",
    });
  });

  it("can be limited to one person", async () => {
    const fetchMock = await openReplanning();
    choose("synchronous_window");
    fireEvent.change(screen.getByLabelText("対象のメンバー"), {
      target: { value: "p-d" },
    });
    send();
    await screen.findByRole("region", { name: "現行チームへの影響" });
    expect(sentEvent(fetchMock)).toMatchObject({ personId: "p-d" });
  });

  it.each([
    ["15", "10"],
    ["10", "10"],
    ["10", "25"],
    ["", "17"],
    ["9.5", "17"],
  ])("does not send an impossible window (%s–%s)", async (start, end) => {
    await openReplanning();
    choose("synchronous_window");
    fireEvent.change(screen.getByLabelText("開始"), {
      target: { value: start },
    });
    fireEvent.change(screen.getByLabelText("終了"), { target: { value: end } });
    expect(
      screen.getByRole("button", { name: "この変更で再計算" }),
    ).toBeDisabled();
  });
});

describe("What-if: mentor_pending", () => {
  it("lets the user pick a registered support and sends its id", async () => {
    const fetchMock = await openReplanning();
    choose("mentor_pending");
    const button = screen.getByRole("button", { name: "この変更で再計算" });
    expect(button).toBeDisabled();
    const select = screen.getByLabelText("承諾が保留に戻る支援");
    const first = within(select).getAllByRole("option")[1] as HTMLOptionElement;
    fireEvent.change(select, { target: { value: first.value } });
    expect(button).toBeEnabled();
    send();
    await screen.findByRole("region", { name: "現行チームへの影響" });
    expect(sentEvent(fetchMock)).toEqual({
      eventType: "mentor_pending",
      offerId: first.value,
    });
  });
});

describe("What-if: the new events are described in the list of applied changes", () => {
  it("offers all ten kinds", async () => {
    await openReplanning();
    const options = within(screen.getByLabelText("起きたこと")).getAllByRole(
      "option",
    );
    expect(options).toHaveLength(10);
  });
});

describe("keeping the team fixed", () => {
  it("is sent with the other conditions and defaults to off", async () => {
    const run = cloneRun();
    const fetchMock = mockFetch({
      ...studioRoutes(run),
      "*/recompute": cloneRecompute("settings"),
    });
    renderWithClient(<ScenarioStudio />);
    await startExploring();
    await screen.findByRole("tab", { name: /Delivery \+ Growth/ });
    fireEvent.click(screen.getByRole("button", { name: "条件変更" }));
    const panel = screen.getByRole("region", { name: /条件の変更/ });
    const box = within(panel).getByLabelText(/現行チームを固定する/);
    expect(box).not.toBeChecked();
    expect(panel).toHaveTextContent(
      "現行チームが登録されているデータセットでのみ使えます",
    );
    fireEvent.click(box);
    fireEvent.click(
      within(panel).getByRole("button", { name: "この条件で再計算" }),
    );
    await waitFor(() => {
      const call = fetchMock.mock.calls.find(([url]) =>
        String(url).endsWith("/recompute"),
      );
      expect(JSON.parse(String(call?.[1]?.body))).toMatchObject({
        keepTeamFixed: true,
      });
    });
  });
});

describe("What-if: asset_reuse_permission_missing", () => {
  async function openWithAssets() {
    const fetchMock = mockFetch({
      ...studioRoutes(structuredClone(realignRun) as unknown as StoredRun),
      "*/recompute": cloneRecompute("absent"),
    });
    renderWithClient(<ReplanningStudio />);
    await screen.findByLabelText("対象のメンバー");
    return fetchMock;
  }

  it("lists only assets that may be named and sends the chosen id", async () => {
    const fetchMock = await openWithAssets();
    choose("asset_reuse_permission_missing");
    const button = screen.getByRole("button", { name: "この変更で再計算" });
    expect(button).toBeDisabled();
    const select = screen.getByLabelText("許可が確認できなくなった資産");
    const names = within(select)
      .getAllByRole("option")
      .map((o) => o.textContent);
    expect(names).toEqual([
      "選択してください",
      "ナレッジ移転テンプレート（架空）",
      "Wiki 整理 Agent（架空）",
      "顧客調整ドラフト Agent（架空）",
    ]);
    expect(names.join("")).not.toContain("顧客X向け");
    fireEvent.change(select, { target: { value: "asset-km-template" } });
    expect(button).toBeEnabled();
    send();
    await screen.findByRole("region", { name: "現行チームへの影響" });
    expect(sentEvent(fetchMock)).toEqual({
      assetId: "asset-km-template",
      eventType: "asset_reuse_permission_missing",
    });
  });
});
