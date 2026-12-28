import { fireEvent, screen, within } from "@testing-library/react";

import { ScenarioStudio } from "../features/tste/scenario-studio";
import type { StoredRun } from "../lib/api/tste";
import realignRun from "./fixtures/tste-run-realign.json";
import {
  cloneRun,
  mockFetch,
  renderWithClient,
  startExploring,
  studioRoutes,
} from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/tste/scenarios",
  useSearchParams: () => new URLSearchParams(),
}));

function realign(): StoredRun {
  return structuredClone(realignRun) as unknown as StoredRun;
}

async function open(run: StoredRun) {
  mockFetch(studioRoutes(run));
  renderWithClient(<ScenarioStudio />);
  await startExploring();
  await screen.findByRole("tab", { name: /Delivery \+ Growth/ });
}

afterEach(() => {
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
});

describe("S6 Re:Align in the scenario studio", () => {
  it("shows no Re:Align tab or panel while the server does not produce one", async () => {
    await open(cloneRun());
    expect(screen.queryByRole("tab", { name: /Re:Align/ })).toBeNull();
    expect(screen.queryByRole("region", { name: /見直す内容/ })).toBeNull();
  });

  it("offers Re:Align as a tab next to the other scenarios", async () => {
    await open(realign());
    expect(screen.getAllByRole("tab")).toHaveLength(5);
    expect(
      screen.getByRole("tab", { name: /Re:Align（配置変更なし）/ }),
    ).toBeInTheDocument();
  });

  it("lists what changes, says nobody is moved, and keeps the team as it is", async () => {
    await open(realign());
    fireEvent.click(screen.getByRole("tab", { name: /Re:Align/ }));
    const panel = await screen.findByRole("region", {
      name: /見直す内容（人員は変更しません）/,
    });
    expect(within(panel).getAllByRole("listitem").length).toBeGreaterThan(5);
    expect(panel).toHaveTextContent("完了条件（DoD）");
    expect(panel).toHaveTextContent("決定の記録");
    expect(panel).toHaveTextContent("提案（チームの合意が必要）");
  });

  it("labels expected effects as unverified hypotheses with no numbers", async () => {
    await open(realign());
    fireEvent.click(screen.getByRole("tab", { name: /Re:Align/ }));
    const panel = await screen.findByRole("region", { name: /見直す内容/ });
    expect(panel).toHaveTextContent("期待される変化（未検証の仮説）");
    expect(panel).toHaveTextContent("手戻りの工数: 改善する見込み");
    expect(panel).toHaveTextContent("レビュー担当の時間負担: 増える見込み");
    expect(panel).toHaveTextContent("数値は示していません");
    expect(panel.textContent).not.toMatch(/\d+%/);
  });

  it("does not claim an executable team when approvals are still pending", async () => {
    await open(realign());
    fireEvent.click(screen.getByRole("tab", { name: /Re:Align/ }));
    expect(screen.queryByText(/実行可能（全条件が確認済み）/)).toBeNull();
  });

  it("explains why Re:Align is missing when there is no current team", async () => {
    const run = cloneRun();
    run.run.unavailablePurposes = [
      {
        detail:
          "現行チームが登録されていないため、人員を変えない案を作れません",
        purpose: "realign",
        reasonCode: "NO_BASELINE_TEAM",
        safeAlternatives: ["現行チームを登録して再計算する"],
      },
    ];
    await open(run);
    expect(
      await screen.findByText(/人員を変えない案の基準となる現行チームがない/),
    ).toBeInTheDocument();
  });
});

describe("S6 layout", () => {
  it("puts the changes in the wide column next to the explanation, not the narrow side column", async () => {
    await open(realign());
    fireEvent.click(screen.getByRole("tab", { name: /Re:Align/ }));
    const center = screen.getByRole("region", { name: "シナリオ" });
    expect(
      within(center).getByRole("region", { name: /見直す内容/ }),
    ).toBeInTheDocument();
  });

  it("does not repeat the same advice in a second panel on the Re:Align tab", async () => {
    await open(realign());
    expect(
      screen.getByRole("region", { name: /現行チームの運営改善案/ }),
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: /Re:Align/ }));
    expect(
      screen.queryByRole("region", { name: /現行チームの運営改善案/ }),
    ).toBeNull();
    expect(
      screen.getByRole("region", { name: /見直す内容/ }),
    ).toBeInTheDocument();
  });
});

describe("S6 layout", () => {
  it("shows what changes after the reasoning, not in the narrow side column", async () => {
    await open(realign());
    fireEvent.click(screen.getByRole("tab", { name: /Re:Align/ }));
    const panel = await screen.findByRole("region", { name: /見直す内容/ });
    expect(panel.closest("aside")).toBeNull();
    const reasoning = screen.getByText("この案が選ばれた理由と前提");
    expect(
      reasoning.compareDocumentPosition(panel) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("does not repeat the same changes as a second 'operating improvement' list", async () => {
    await open(realign());
    expect(
      screen.getByRole("region", { name: /現行チームの運営改善案/ }),
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: /Re:Align/ }));
    await screen.findByRole("region", { name: /見直す内容/ });
    expect(
      screen.queryByRole("region", { name: /現行チームの運営改善案/ }),
    ).toBeNull();
  });
});

describe("S6 and reusable assets", () => {
  async function openS6() {
    await open(realign());
    fireEvent.click(screen.getByRole("tab", { name: /Re:Align/ }));
    return screen.findByRole("region", { name: /見直す内容/ });
  }

  it("shows a usable template as a proposal and unconfirmed agents as waiting for approval", async () => {
    const panel = await openS6();
    expect(panel).toHaveTextContent("既存資産の再利用");
    expect(panel).toHaveTextContent("ナレッジ移転テンプレート（架空）");
    expect(panel).toHaveTextContent("Agent による下書き支援");
    expect(panel).toHaveTextContent("下書きのみ。内容は担当者がレビューする");
    expect(
      within(panel).getAllByText("利用の承認・確認待ち（確定扱いにしない）"),
    ).toHaveLength(2);
  });

  it("says assets do not replace people's qualifications", async () => {
    const panel = await openS6();
    expect(panel).toHaveTextContent("資格や担当者の代わりにはならない");
  });

  it("only counts the assets that may not be reused, and never names them", async () => {
    const panel = await openS6();
    expect(panel).toHaveTextContent(
      "再利用が許可されていない資産が 1 件あり、利用できません",
    );
    expect(panel).toHaveTextContent("名称や内容は表示しません");
    for (const secret of [
      "顧客X向け",
      "別案件チーム",
      "asset-restricted",
      "再利用不可",
    ]) {
      expect(document.body.textContent).not.toContain(secret);
    }
  });

  it("explains the open approval in the uncertainties", async () => {
    await openS6();
    expect(
      screen.getAllByText(/の再利用権限が未確認（承認前は使えません）/).length,
    ).toBeGreaterThan(0);
    expect(screen.getByText(/ASSET_NOT_PERMITTED/)).toBeInTheDocument();
  });

  it("describes the expected effect of reuse as a hypothesis", async () => {
    const panel = await openS6();
    expect(panel).toHaveTextContent("重複作業の工数: 改善する見込み");
  });
});

describe("S4 Opportunity and S5 Resilience", () => {
  async function openTab(name: RegExp) {
    await open(realign());
    fireEvent.click(screen.getByRole("tab", { name }));
  }

  it("offers both next to the other scenarios", async () => {
    await open(realign());
    expect(
      screen.getByRole("tab", { name: /Opportunity/ }),
    ).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /Resilience/ })).toBeInTheDocument();
  });

  it("explains S4 in counts and says unanswered help is not counted as confirmed", async () => {
    await openTab(/Opportunity/);
    const panel = await screen.findByRole("region", { name: "チーム外の支援" });
    expect(panel).toHaveTextContent("再利用できる資産 1 件");
    expect(panel).toHaveTextContent(
      "承諾や承認を得るまでは、確定した支援には数えません",
    );
  });

  it("lists S5 stand-ins by role, with pseudonyms, and says they are only proposals", async () => {
    await openTab(/Resilience/);
    const panel = await screen.findByRole("region", {
      name: "副担当（欠員時の引継ぎ）",
    });
    expect(within(panel).getAllByRole("listitem")).toHaveLength(4);
    expect(panel).toHaveTextContent("副担当 Aさん（架空）");
    expect(panel).toHaveTextContent("副担当のいない必須 Role: 0 件");
    expect(panel).toHaveTextContent("副担当は平常時の稼働には数えません");
    expect(panel).toHaveTextContent("決裁の確認の対象にもなっていません");
  });

  it("shows no stand-in panel on a scenario that has none", async () => {
    await openTab(/Balanced/);
    expect(
      screen.queryByRole("region", { name: /副担当|チーム外の支援/ }),
    ).toBeNull();
  });

  it("no longer calls the two purposes 'coming soon'", async () => {
    await open(realign());
    expect(document.body.textContent).not.toContain("準備中");
  });
});
