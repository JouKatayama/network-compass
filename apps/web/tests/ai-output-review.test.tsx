import {
  cleanup,
  fireEvent,
  screen,
  waitFor,
  within,
} from "@testing-library/react";

import { AiOutputReview } from "../features/review/ai-output-review";
import {
  EMPTY_NOTES,
  INITIAL_STATES,
  NOTE_MAX,
  SAMPLES,
  VIEWPOINTS,
  canDraft,
  composeRequest,
  tally,
} from "../features/review/review-model";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/growth/review",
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

const sample = SAMPLES[0]!;

describe("composeRequest", () => {
  it("puts the explanation first, then open, unchecked and checked points with their notes", () => {
    const text = composeRequest({
      ask: "前提の書き方",
      explanation: "  手順を減らす案として読んだ  ",
      notes: { ...EMPTY_NOTES, counter: "例外\nの扱い", purpose: "依頼どおり" },
      sample,
      states: {
        ...INITIAL_STATES,
        counter: "unresolved",
        evidence: "unresolved",
        purpose: "checked",
      },
    });
    expect(text).toBe(
      [
        "レビューのお願いです。",
        "",
        "【対象】",
        `${sample.title}（AI が作った下書き・合成のサンプル）`,
        "",
        "【私の説明】",
        "手順を減らす案として読んだ",
        "",
        "【まだ解決していない点】",
        "・根拠",
        "・反証: 例外 の扱い",
        "",
        "【まだ確かめていない点】",
        "・前提",
        "・制約",
        "・代替案",
        "",
        "【確かめた点】",
        "・目的: 依頼どおり",
        "",
        "【見てほしいこと】",
        "前提の書き方",
        "",
        "採否の判断は、権限を持つ人が正式な手続きで行います。よろしくお願いします。",
      ].join("\n"),
    );
  });

  it("leaves out a section with nothing in it, and the ask when it is blank", () => {
    const allChecked = Object.fromEntries(
      VIEWPOINTS.map((v) => [v.id, "checked"]),
    ) as typeof INITIAL_STATES;
    const text = composeRequest({
      ask: "  ",
      explanation: "x",
      notes: EMPTY_NOTES,
      sample,
      states: allChecked,
    });
    expect(text).not.toContain("まだ解決していない点");
    expect(text).not.toContain("まだ確かめていない点");
    expect(text).not.toContain("見てほしいこと");
    expect(text).toContain("【確かめた点】");
  });

  it("needs the person's own explanation", () => {
    expect(canDraft({ explanation: "" })).toBe(false);
    expect(canDraft({ explanation: "  \n " })).toBe(false);
    expect(canDraft({ explanation: "読んだ" })).toBe(true);
  });

  it("counts the person's own marks", () => {
    expect(
      tally({ ...INITIAL_STATES, counter: "unresolved", purpose: "checked" }),
    ).toEqual({ checked: 1, unchecked: 4, unresolved: 1 });
  });
});

function open() {
  const fetchMock = mockFetch({});
  vi.stubGlobal("fetch", fetchMock);
  renderWithClient(<AiOutputReview />);
  return fetchMock;
}

const type = (label: string, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });

const markAs = (viewpoint: string, state: string) =>
  fireEvent.click(
    within(screen.getByTestId(`review-point-${viewpoint}`)).getByRole("radio", {
      name: state,
    }),
  );

const confirmBox = () =>
  screen.getByRole("checkbox", { name: /自分で確かめました/ });

describe("AiOutputReview", () => {
  it("starts every viewpoint as unchecked and drafts only after the explanation", async () => {
    const writeText = vi.fn<(text: string) => Promise<void>>(
      async () => undefined,
    );
    vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText } });
    open();
    expect(screen.getByTestId("review-tally")).toHaveTextContent(
      "未確認 6・確認済み 0・未解決 0",
    );
    expect(screen.getByTestId("review-empty")).toBeInTheDocument();
    const copy = screen.getByRole("button", { name: "依頼をコピー" });
    expect(copy).toBeDisabled();
    expect(confirmBox()).toBeDisabled();

    markAs("evidence", "未解決");
    markAs("purpose", "確認済み");
    type("根拠のメモ", "出典がない");
    expect(screen.getByTestId("review-tally")).toHaveTextContent(
      "未確認 4・確認済み 1・未解決 1",
    );
    type("私の説明", "手順の案として読んだ");
    const draft = screen.getByTestId("review-draft");
    expect(draft).toHaveTextContent("・根拠: 出典がない");
    expect(draft).toHaveTextContent(sample.title);
    expect(copy).toBeDisabled();
    fireEvent.click(confirmBox());
    fireEvent.click(copy);
    await waitFor(() => expect(writeText).toHaveBeenCalledTimes(1));
    expect(writeText.mock.calls[0]![0]).toContain("手順の案として読んだ");
    expect(await screen.findByRole("status")).toHaveTextContent(
      "コピーしました",
    );
  });

  it("asks for the check again after any change", () => {
    open();
    type("私の説明", "a");
    fireEvent.click(confirmBox());
    expect(confirmBox()).toBeChecked();
    markAs("counter", "未解決");
    expect(confirmBox()).not.toBeChecked();
    fireEvent.click(confirmBox());
    type("見てほしいこと", "b");
    expect(confirmBox()).not.toBeChecked();
  });

  it("says so when the copy fails", async () => {
    vi.stubGlobal("navigator", {
      ...navigator,
      clipboard: { writeText: () => Promise.reject(new Error("denied")) },
    });
    open();
    type("私の説明", "a");
    fireEvent.click(confirmBox());
    fireEvent.click(screen.getByRole("button", { name: "依頼をコピー" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("手でコピー");
  });

  it("shows the chosen sample and starts over when another is chosen", () => {
    open();
    expect(screen.getByTestId("review-body")).toHaveTextContent(
      sample.body[0]!,
    );
    markAs("purpose", "確認済み");
    type("私の説明", "a");
    const third = SAMPLES[2]!;
    fireEvent.click(screen.getByRole("radio", { name: third.title }));
    expect(screen.getByTestId("review-body")).toHaveTextContent(third.body[0]!);
    expect(screen.getByTestId("review-refs")).toHaveTextContent(
      "参照は付いていません",
    );
    expect(screen.getByLabelText("私の説明")).toHaveValue("");
    expect(screen.getByTestId("review-tally")).toHaveTextContent("確認済み 0");
  });

  it("starts over on request", () => {
    open();
    markAs("purpose", "確認済み");
    type("目的のメモ", "m");
    type("私の説明", "a");
    fireEvent.click(screen.getByRole("button", { name: "最初からやり直す" }));
    expect(screen.getByLabelText("目的のメモ")).toHaveValue("");
    expect(screen.getByLabelText("私の説明")).toHaveValue("");
    expect(screen.getByTestId("review-tally")).toHaveTextContent("確認済み 0");
  });

  it("caps each text at the limit", () => {
    open();
    type("私の説明", "あ".repeat(NOTE_MAX + 20));
    expect(
      (screen.getByLabelText("私の説明") as HTMLTextAreaElement).value,
    ).toHaveLength(NOTE_MAX);
    type("反証のメモ", "い".repeat(NOTE_MAX + 1));
    expect(
      (screen.getByLabelText("反証のメモ") as HTMLTextAreaElement).value,
    ).toHaveLength(NOTE_MAX);
  });

  it("sends nothing to a server and keeps nothing in the browser", async () => {
    const setItem = vi.spyOn(Storage.prototype, "setItem");
    const fetchMock = open();
    type("私の説明", "SENTINEL-UI18");
    type("目的のメモ", "SENTINEL-UI18");
    fireEvent.click(confirmBox());
    await new Promise((resolve) => setTimeout(resolve, 30));
    for (const [url, init] of fetchMock.mock.calls) {
      expect(String(url)).not.toContain("review");
      expect(String(init?.body ?? "")).not.toContain("SENTINEL-UI18");
    }
    expect(
      setItem.mock.calls.some(([, value]) =>
        String(value).includes("SENTINEL-UI18"),
      ),
    ).toBe(false);
  });

  it("has no score, verdict or approval", () => {
    open();
    const page = screen.getByRole("main");
    const text = page.textContent ?? "";
    expect(text).not.toMatch(
      /%|％|スコア|総合評価|信頼度|リスク評価|修正版を生成|AI の判定|理解度/,
    );
    expect(
      within(page).queryByRole("button", { name: /承認|保存|送信/ }),
    ).toBeNull();
    expect(text).toContain("この画面に承認はありません");
  });
});
