import {
  cleanup,
  fireEvent,
  screen,
  waitFor,
  within,
} from "@testing-library/react";

import { RuleEvolution } from "../features/rule-evolution/rule-evolution";
import {
  EMPTY_DETAILS,
  SAMPLES,
  TEXT_MAX,
  changes,
  composeDraft,
  missing,
} from "../features/rule-evolution/rule-model";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/team-improvement/rules",
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  window.sessionStorage.clear();
  window.localStorage.clear();
});

const first = SAMPLES[0]!;
const flow = first.items.find((i) => i.id === "flow")!;

describe("rule model", () => {
  it("counts only items whose wording really changes", () => {
    expect(
      changes(first, {
        docs: "  ",
        flow: "メンバー → チームリードの 2 段階",
        scope: ` ${first.items.find((i) => i.id === "scope")!.current} `,
      }).map((c) => c.item.id),
    ).toEqual(["flow"]);
  });

  it("names what is missing: a change, a reason, a scope, a right-way-round period", () => {
    expect(missing(first, {}, EMPTY_DETAILS)).toEqual([
      "変える項目",
      "変えたい理由",
      "試す範囲",
    ]);
    const ok = {
      ...EMPTY_DETAILS,
      reason: "待ちが長い",
      scope: "sample-a" as const,
    };
    expect(missing(first, { flow: "2 段階" }, ok)).toEqual([]);
    expect(
      missing(
        first,
        { flow: "2 段階" },
        { ...ok, from: "2027-02-01", to: "2027-01-01" },
      ),
    ).toEqual(["正しい期間（終わりが始まりより前）"]);
    expect(
      missing(
        first,
        { flow: "2 段階" },
        { ...ok, from: "2027-01-01", to: "2027-01-01" },
      ),
    ).toEqual([]);
  });

  it("does not take a reason of only spaces", () => {
    expect(
      missing(
        first,
        { flow: "2 段階" },
        { ...EMPTY_DETAILS, reason: " \n ", scope: "sample-a" },
      ),
    ).toEqual(["変えたい理由"]);
  });

  it("drafts now and proposed side by side, says the effect is not measured, and keeps the rule", () => {
    const text = composeDraft(
      first,
      { flow: "メンバー → チームリードの 2 段階" },
      {
        ...EMPTY_DETAILS,
        from: "2027-01-10",
        measure: " 確認までの日数 ",
        reason: " 少額でも待ちが長い ",
        scope: "sample-b",
        to: "2027-03-10",
      },
    );
    expect(text).toBe(
      [
        "ルールの見直しの提案（下書き）です。",
        "",
        `【対象のルール】${first.title}（合成のサンプル）`,
        "",
        "【変える項目】",
        "・承認の流れ",
        `  今: ${flow.current}`,
        "  案: メンバー → チームリードの 2 段階",
        "",
        "【変えたい理由】",
        "少額でも待ちが長い",
        "",
        "【見込み】",
        "未記入",
        "（効果は未計測。数字は試行の後に、母数と期間をつけて書く）",
        "",
        "【試し方】",
        "範囲: サンプル案件 B のみ",
        "期間: 2027-01-10 〜 2027-03-10",
        "確かめること: 確認までの日数",
        "",
        "承認されるまで、今のルールのままです。この下書きは何も変えていません。",
      ].join("\n"),
    );
  });

  it("says the period is undecided and leaves out empty trial lines", () => {
    const text = composeDraft(
      first,
      { flow: "x" },
      {
        ...EMPTY_DETAILS,
        expected: "短くなる見込み",
        reason: "r",
        scope: "sample-a",
      },
    );
    expect(text).toContain("期間: 未定");
    expect(text).toContain("【見込み】\n短くなる見込み");
    expect(text).not.toContain("確かめること");
    expect(text).not.toContain("止める条件");
  });
});

function open() {
  const fetchMock = mockFetch({});
  vi.stubGlobal("fetch", fetchMock);
  renderWithClient(<RuleEvolution />);
  return fetchMock;
}

const type = (label: string, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });

const confirmBox = () =>
  screen.getByRole("checkbox", { name: /内容を自分で確かめました/ });

function fillReady() {
  type("承認の流れの案", "メンバー → チームリードの 2 段階");
  type("変えたい理由（必須）", "少額でも待ちが長い");
  fireEvent.click(screen.getByRole("radio", { name: "サンプル案件 A のみ" }));
}

describe("RuleEvolution", () => {
  it("shows the rule in force beside an empty proposal, and lists what is missing", () => {
    open();
    expect(screen.getByTestId("rule-item-flow")).toHaveTextContent(
      flow.current,
    );
    expect(screen.getByLabelText("承認の流れの案")).toHaveValue("");
    expect(screen.getByTestId("rule-missing")).toHaveTextContent(
      "変える項目・変えたい理由・試す範囲",
    );
    expect(confirmBox()).toBeDisabled();
  });

  it("drafts once complete, and copies only after the check", async () => {
    const writeText = vi.fn<(text: string) => Promise<void>>(
      async () => undefined,
    );
    vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText } });
    open();
    fillReady();
    expect(screen.getByTestId("rule-diff")).toHaveTextContent(
      `承認の流れ: 今「${flow.current}」→ 案「メンバー → チームリードの 2 段階」`,
    );
    const copy = screen.getByRole("button", { name: "下書きをコピー" });
    expect(copy).toBeDisabled();
    fireEvent.click(confirmBox());
    fireEvent.click(copy);
    await waitFor(() => expect(writeText).toHaveBeenCalledTimes(1));
    expect(writeText.mock.calls[0]![0]).toContain("範囲: サンプル案件 A のみ");
    expect(await screen.findByRole("status")).toHaveTextContent(
      "コピーしました",
    );
  });

  it("asks for the check again after any change", () => {
    open();
    fillReady();
    fireEvent.click(confirmBox());
    type("止める条件（任意）", "差し戻しが増える");
    expect(confirmBox()).not.toBeChecked();
    fireEvent.click(confirmBox());
    fireEvent.click(screen.getByRole("radio", { name: "サンプル案件 B のみ" }));
    expect(confirmBox()).not.toBeChecked();
  });

  it("holds the draft back while the period is the wrong way round", () => {
    open();
    fillReady();
    type("試す期間の始まり", "2027-02-01");
    type("試す期間の終わり", "2027-01-01");
    expect(screen.queryByTestId("rule-draft-text")).toBeNull();
    expect(screen.getByTestId("rule-missing")).toHaveTextContent("正しい期間");
  });

  it("says so when the copy fails", async () => {
    vi.stubGlobal("navigator", {
      ...navigator,
      clipboard: { writeText: () => Promise.reject(new Error("denied")) },
    });
    open();
    fillReady();
    fireEvent.click(confirmBox());
    fireEvent.click(screen.getByRole("button", { name: "下書きをコピー" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("手でコピー");
  });

  it("starts over when another rule is chosen", () => {
    open();
    fillReady();
    const third = SAMPLES[2]!;
    fireEvent.click(screen.getByRole("radio", { name: third.title }));
    expect(screen.getByTestId("rule-item-reviewers")).toBeInTheDocument();
    expect(screen.getByLabelText("変えたい理由（必須）")).toHaveValue("");
    expect(
      screen.getByRole("radio", { name: "サンプル案件 A のみ" }),
    ).not.toBeChecked();
    expect(screen.getByTestId("rule-missing")).toHaveTextContent("変える項目");
  });

  it("caps each text", () => {
    open();
    type("承認の流れの案", "あ".repeat(TEXT_MAX + 3));
    expect(
      (screen.getByLabelText("承認の流れの案") as HTMLTextAreaElement).value,
    ).toHaveLength(TEXT_MAX);
    type("変えたい理由（必須）", "い".repeat(TEXT_MAX + 3));
    expect(
      (screen.getByLabelText("変えたい理由（必須）") as HTMLTextAreaElement)
        .value,
    ).toHaveLength(TEXT_MAX);
  });

  it("shows the stages as reading only, and has no approval, effect figure or whole-organisation scope", () => {
    open();
    const stages = within(screen.getByTestId("rule-stages")).getAllByRole(
      "listitem",
    );
    expect(stages[0]).toHaveTextContent("この画面");
    expect(stages.some((s) => s.textContent?.includes("正式な承認"))).toBe(
      true,
    );
    const main = screen.getByRole("main");
    expect(main.textContent ?? "").not.toMatch(
      /%|％|万円|平均\s*\d|全社|全プロジェクト|承認済み/,
    );
    expect(
      within(main).queryByRole("button", { name: /承認|適用|展開|保存|送信/ }),
    ).toBeNull();
  });

  it("sends nothing to a server and keeps nothing in the browser", async () => {
    const setItem = vi.spyOn(Storage.prototype, "setItem");
    const fetchMock = open();
    type("承認の流れの案", "SENTINEL-UI28");
    type("変えたい理由（必須）", "SENTINEL-UI28");
    await new Promise((resolve) => setTimeout(resolve, 30));
    for (const [url, init] of fetchMock.mock.calls) {
      expect(String(url)).not.toContain("rules");
      expect(String(init?.body ?? "")).not.toContain("SENTINEL-UI28");
    }
    expect(
      setItem.mock.calls.some(([, v]) => String(v).includes("SENTINEL-UI28")),
    ).toBe(false);
  });
});
