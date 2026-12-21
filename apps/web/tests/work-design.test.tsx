import {
  cleanup,
  fireEvent,
  screen,
  waitFor,
  within,
} from "@testing-library/react";

import { WorkDesign } from "../features/work-design/work-design";
import {
  EMPTY_TRIAL,
  SAMPLES,
  TEXT_MAX,
  allowed,
  complete,
  composeDraft,
  emptyPlan,
  trialError,
  type Plan,
} from "../features/work-design/work-model";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/team-design/work",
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
const task = (sampleIndex: number, id: string) =>
  SAMPLES[sampleIndex]!.tasks.find((t) => t.id === id)!;

const fullPlan: Plan = {
  "w1-1": "automation",
  "w1-2": "human_led",
  "w1-3": "ai_assisted",
  "w1-4": "human_final",
  "w1-5": "ai_assisted",
};

describe("work model", () => {
  it("refuses automation only where the sample says why", () => {
    expect(allowed(task(0, "w1-1"), "automation")).toBe(true);
    expect(allowed(task(0, "w1-4"), "automation")).toBe(false);
    expect(allowed(task(0, "w1-4"), "human_final")).toBe(true);
    expect(allowed(task(0, "w1-2"), "automation")).toBe(false);
    for (const s of SAMPLES)
      expect(s.tasks.some((t) => t.noAutomation !== null)).toBe(true);
  });

  it("has no sample about people's evaluation, placement or hiring", () => {
    const text = JSON.stringify(SAMPLES);
    expect(text).not.toMatch(/採用|評価|配置|候補者|人事|昇格/);
  });

  it("is complete only when every task has a column", () => {
    expect(complete(first, emptyPlan(first))).toBe(false);
    expect(complete(first, { ...fullPlan, "w1-5": null })).toBe(false);
    expect(complete(first, fullPlan)).toBe(true);
  });

  it("refuses a period that ends before it starts", () => {
    expect(
      trialError({ ...EMPTY_TRIAL, from: "2027-01-10", to: "2027-01-09" }),
    ).not.toBeNull();
    expect(
      trialError({ ...EMPTY_TRIAL, from: "2027-01-10", to: "2027-01-10" }),
    ).toBeNull();
    expect(trialError({ ...EMPTY_TRIAL, to: "2027-01-09" })).toBeNull();
  });

  it("drafts the columns in a fixed order, the kept tasks and the trial", () => {
    const text = composeDraft({
      keep: new Set(["w1-3"]),
      plan: fullPlan,
      sample: first,
      trial: {
        check: " 回答の期限 ",
        from: "2027-01-10",
        stopWhen: "",
        to: "2027-02-10",
      },
    });
    expect(text).toBe(
      [
        `【対象】${first.title}（合成のサンプル）`,
        `【目的】${first.purpose}`,
        "",
        "【今】すべての作業を人が行っている",
        "",
        "【人が主導】",
        "・受け付けたことを知らせる（受付。扱うもの: 問い合わせた人の連絡先）",
        "",
        "【AI が支援】",
        "・回答の下書きを作る（回答。扱うもの: 過去の回答集（合成））",
        "・月ごとに傾向をまとめる（振り返り。扱うもの: 対応の件数と種類）",
        "",
        "【自動化の候補】",
        "・問い合わせの種類を分ける（受付。扱うもの: 問い合わせの本文）",
        "",
        "【人の最終判断】",
        "・回答を確かめて送る（回答。扱うもの: 回答の下書き）",
        "",
        "【自分で続けたい作業】",
        "・回答の下書きを作る",
        "",
        "【試し方】",
        "期間: 2027-01-10 〜 2027-02-10",
        "確かめること: 回答の期限",
        "",
        "試すかどうかは、正式な承認者が判断します。この下書きは提案で、何も始めていません。",
      ].join("\n"),
    );
  });

  it("says the trial is undecided and leaves out empty columns", () => {
    const allHuman = Object.fromEntries(
      first.tasks.map((t) => [t.id, "human_led"]),
    ) as Plan;
    const text = composeDraft({
      keep: new Set(),
      plan: allHuman,
      sample: first,
      trial: EMPTY_TRIAL,
    });
    expect(text).toContain("【試し方】\n未定");
    expect(text).not.toContain("【自動化の候補】");
    expect(text).not.toContain("【自分で続けたい作業】");
  });
});

function open() {
  const fetchMock = mockFetch({});
  vi.stubGlobal("fetch", fetchMock);
  renderWithClient(<WorkDesign />);
  return fetchMock;
}

const select = (name: string) =>
  screen.getByRole("combobox", { name: `${name}の分け方` });

function placeAll(plan: Plan) {
  for (const t of first.tasks)
    fireEvent.change(select(t.name), { target: { value: plan[t.id] } });
}

const confirmBox = () =>
  screen.getByRole("checkbox", { name: /内容を自分で確かめました/ });

describe("WorkDesign", () => {
  it("disables automation for a task that contains a formal decision, and says why", () => {
    open();
    const decision = select("回答を確かめて送る");
    const option = within(decision).getByRole("option", {
      name: "自動化の候補",
    }) as HTMLOptionElement;
    expect(option.disabled).toBe(true);
    expect(screen.getByTestId("work-task-w1-4")).toHaveTextContent(
      "正式な判断を含むため",
    );
    const free = within(select("問い合わせの種類を分ける")).getByRole(
      "option",
      { name: "自動化の候補" },
    ) as HTMLOptionElement;
    expect(free.disabled).toBe(false);
  });

  it("drafts only when every task is placed, and copies only after the check", async () => {
    const writeText = vi.fn<(text: string) => Promise<void>>(
      async () => undefined,
    );
    vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText } });
    open();
    expect(screen.getByTestId("work-left")).toHaveTextContent("5 件");
    const copy = screen.getByRole("button", { name: "下書きをコピー" });
    placeAll({ ...fullPlan, "w1-5": null as never });
    expect(screen.getByTestId("work-left")).toHaveTextContent("1 件");
    expect(screen.getByTestId("work-empty")).toBeInTheDocument();
    expect(confirmBox()).toBeDisabled();
    placeAll(fullPlan);
    expect(screen.queryByTestId("work-left")).toBeNull();
    expect(
      within(screen.getByTestId("work-column-automation")).getByText(
        "問い合わせの種類を分ける",
      ),
    ).toBeInTheDocument();
    expect(screen.getByTestId("work-draft-text")).toHaveTextContent(
      "【人の最終判断】",
    );
    expect(copy).toBeDisabled();
    fireEvent.click(confirmBox());
    fireEvent.click(copy);
    await waitFor(() => expect(writeText).toHaveBeenCalledTimes(1));
    expect(writeText.mock.calls[0]![0]).toContain("回答を確かめて送る");
    expect(await screen.findByRole("status")).toHaveTextContent(
      "コピーしました",
    );
  });

  it("asks for the check again after any change", () => {
    open();
    placeAll(fullPlan);
    fireEvent.click(confirmBox());
    fireEvent.click(
      screen.getByRole("checkbox", {
        name: "回答の下書きを作るを自分で続けたい",
      }),
    );
    expect(confirmBox()).not.toBeChecked();
    expect(screen.getByTestId("work-draft-text")).toHaveTextContent(
      "【自分で続けたい作業】",
    );
    fireEvent.click(confirmBox());
    fireEvent.change(screen.getByLabelText("止める条件"), {
      target: { value: "期限を守れない" },
    });
    expect(confirmBox()).not.toBeChecked();
  });

  it("holds the draft back while the period is the wrong way round", () => {
    open();
    placeAll(fullPlan);
    fireEvent.change(screen.getByLabelText("試す期間の始まり"), {
      target: { value: "2027-02-01" },
    });
    fireEvent.change(screen.getByLabelText("試す期間の終わり"), {
      target: { value: "2027-01-01" },
    });
    expect(screen.getByRole("alert")).toHaveTextContent("終わりの日");
    expect(screen.queryByTestId("work-draft-text")).toBeNull();
    expect(screen.getByTestId("work-empty")).toHaveTextContent("期間を直す");
  });

  it("says so when the copy fails", async () => {
    vi.stubGlobal("navigator", {
      ...navigator,
      clipboard: { writeText: () => Promise.reject(new Error("denied")) },
    });
    open();
    placeAll(fullPlan);
    fireEvent.click(confirmBox());
    fireEvent.click(screen.getByRole("button", { name: "下書きをコピー" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("手でコピー");
  });

  it("starts over when another sample is chosen", () => {
    open();
    placeAll(fullPlan);
    fireEvent.change(screen.getByLabelText("確かめること"), {
      target: { value: "x" },
    });
    const second = SAMPLES[1]!;
    fireEvent.click(screen.getByRole("radio", { name: second.title }));
    expect(screen.getByTestId("work-left")).toHaveTextContent(
      `${second.tasks.length} 件`,
    );
    expect(screen.getByLabelText("確かめること")).toHaveValue("");
    expect(screen.getByTestId("work-task-w2-4")).toBeInTheDocument();
  });

  it("caps the trial texts", () => {
    open();
    fireEvent.change(screen.getByLabelText("止める条件"), {
      target: { value: "あ".repeat(TEXT_MAX + 5) },
    });
    expect(
      (screen.getByLabelText("止める条件") as HTMLTextAreaElement).value,
    ).toHaveLength(TEXT_MAX);
  });

  it("sends nothing to a server, keeps nothing, and has no start, rank or score", async () => {
    const setItem = vi.spyOn(Storage.prototype, "setItem");
    const fetchMock = open();
    placeAll(fullPlan);
    fireEvent.change(screen.getByLabelText("確かめること"), {
      target: { value: "SENTINEL-UI32" },
    });
    await new Promise((resolve) => setTimeout(resolve, 30));
    for (const [url, init] of fetchMock.mock.calls) {
      expect(String(url)).not.toContain("work");
      expect(String(init?.body ?? "")).not.toContain("SENTINEL-UI32");
    }
    expect(
      setItem.mock.calls.some(([, v]) => String(v).includes("SENTINEL-UI32")),
    ).toBe(false);
    const main = screen.getByRole("main");
    expect(main.textContent ?? "").not.toMatch(
      /%|％|スコア|機会性|高\/中\/低|運用計画へ進む/,
    );
    expect(
      within(main).queryByRole("button", { name: /開始|進む|承認|保存|送信/ }),
    ).toBeNull();
  });
});
