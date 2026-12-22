import {
  cleanup,
  fireEvent,
  screen,
  waitFor,
  within,
} from "@testing-library/react";

import { LeadershipStudio } from "../features/leadership/leadership-studio";
import {
  FIELD_MAX,
  TEMPLATES,
  composeNote,
  hasContent,
} from "../features/leadership/leadership-model";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/collaboration/leadership",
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

const byId = (id: string) => TEMPLATES.find((t) => t.id === id)!;

describe("composeNote", () => {
  it("keeps the template's order, skips empty fields, and lists several lines", () => {
    const note = composeNote(byId("one_on_one"), {
      agenda: "リリースの段取り\n\n  レビューの分担 ",
      mine: "資料を共有する",
      share: "   ",
    });
    expect(note).toBe(
      [
        "1on1 の準備（自分用）",
        "",
        "【自分から話したいこと】",
        "・リリースの段取り",
        "・レビューの分担",
        "",
        "【次までに自分がすること】資料を共有する",
      ].join("\n"),
    );
  });

  it("writes a one-line field on one line, and a date as it is", () => {
    const note = composeNote(byId("delegation"), {
      deadline: "2027-01-20",
      purpose: "顧客への説明を\n分かりやすくする",
    });
    expect(note).toBe(
      [
        "任せる仕事の目的と範囲",
        "",
        "【目的（なぜ必要か）】顧客への説明を 分かりやすくする",
        "",
        "【期限】2027-01-20",
      ].join("\n"),
    );
  });

  it("has content only when a field of this template is written", () => {
    expect(hasContent(byId("feedback"), {})).toBe(false);
    expect(hasContent(byId("feedback"), { action: " \n " })).toBe(false);
    expect(hasContent(byId("feedback"), { agenda: "別の型の欄" })).toBe(false);
    expect(hasContent(byId("feedback"), { action: "説明が具体的" })).toBe(true);
  });

  it("asks for behaviour, not personality, and never for scores or moods", () => {
    const words = JSON.stringify(TEMPLATES);
    expect(words).toContain("人柄ではなく");
    expect(words).not.toMatch(
      /スコア|点数|%|ストレス度|エンゲージメント|心理的安全性/,
    );
  });
});

function open() {
  const fetchMock = mockFetch({});
  vi.stubGlobal("fetch", fetchMock);
  renderWithClient(<LeadershipStudio />);
  return fetchMock;
}

const type = (label: string, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });

const confirmBox = () =>
  screen.getByRole("checkbox", { name: /私的な事情や評価を書いていない/ });

describe("LeadershipStudio", () => {
  it("drafts once something is written, and copies only after the check", async () => {
    const writeText = vi.fn<(text: string) => Promise<void>>(
      async () => undefined,
    );
    vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText } });
    open();
    expect(screen.getByTestId("lead-empty")).toBeInTheDocument();
    const copy = screen.getByRole("button", { name: "下書きをコピー" });
    expect(confirmBox()).toBeDisabled();
    type("相手に聞きたいこと", "困っていること");
    expect(screen.getByTestId("lead-draft")).toHaveTextContent(
      "【相手に聞きたいこと】困っていること",
    );
    expect(copy).toBeDisabled();
    fireEvent.click(confirmBox());
    fireEvent.click(copy);
    await waitFor(() => expect(writeText).toHaveBeenCalledTimes(1));
    expect(writeText.mock.calls[0]![0]).toContain("困っていること");
    expect(await screen.findByRole("status")).toHaveTextContent(
      "コピーしました",
    );
  });

  it("asks for the check again after the text changes", () => {
    open();
    type("相手に聞きたいこと", "a");
    fireEvent.click(confirmBox());
    type("相手に聞きたいこと", "ab");
    expect(confirmBox()).not.toBeChecked();
  });

  it("says so when the copy fails", async () => {
    vi.stubGlobal("navigator", {
      ...navigator,
      clipboard: { writeText: () => Promise.reject(new Error("denied")) },
    });
    open();
    type("相手に聞きたいこと", "a");
    fireEvent.click(confirmBox());
    fireEvent.click(screen.getByRole("button", { name: "下書きをコピー" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("手でコピー");
  });

  it("switches template with its own fields and points, starting empty", () => {
    open();
    type("相手に聞きたいこと", "a");
    fireEvent.click(
      screen.getByRole("radio", { name: "具体的なフィードバック" }),
    );
    expect(screen.queryByLabelText("相手に聞きたいこと")).toBeNull();
    expect(screen.getByLabelText("見えた行動")).toHaveValue("");
    expect(screen.getByTestId("lead-empty")).toBeInTheDocument();
    expect(screen.getByTestId("lead-points")).toHaveTextContent(
      "人事評価の記録ではない",
    );
    fireEvent.click(screen.getByRole("radio", { name: "支援の約束" }));
    expect(screen.getByLabelText("いつまでに")).toHaveAttribute("type", "date");
  });

  it("does not bring back what was written after switching away and back", () => {
    open();
    type("相手に聞きたいこと", "前の内容");
    fireEvent.click(screen.getByRole("radio", { name: "支援の約束" }));
    fireEvent.click(screen.getByRole("radio", { name: "1on1 の準備" }));
    expect(screen.getByLabelText("相手に聞きたいこと")).toHaveValue("");
  });

  it("clears on request and caps each field", () => {
    open();
    type("自分から話したいこと", "あ".repeat(FIELD_MAX + 9));
    expect(
      (screen.getByLabelText("自分から話したいこと") as HTMLTextAreaElement)
        .value,
    ).toHaveLength(FIELD_MAX);
    fireEvent.click(screen.getByRole("button", { name: "消す" }));
    expect(screen.getByLabelText("自分から話したいこと")).toHaveValue("");
    expect(screen.getByTestId("lead-empty")).toBeInTheDocument();
  });

  it("warns about private matters and points to the official desk", () => {
    open();
    expect(screen.getByTestId("lead-sensitive")).toHaveTextContent("公式窓口");
  });

  it("has no score, mood, member list or AI summary", () => {
    open();
    const main = screen.getByRole("main");
    expect(main.textContent ?? "").not.toMatch(
      /チームヘルス|%|％|スコア|ストレス傾向|インサイト|AI による|メンバーを選ぶ/,
    );
    expect(within(main).queryAllByRole("combobox")).toHaveLength(0);
    expect(within(main).queryByRole("img")).toBeNull();
  });

  it("sends nothing to a server and keeps nothing in the browser", async () => {
    const setItem = vi.spyOn(Storage.prototype, "setItem");
    const fetchMock = open();
    type("自分から話したいこと", "SENTINEL-UI19");
    fireEvent.click(confirmBox());
    await new Promise((resolve) => setTimeout(resolve, 30));
    for (const [url, init] of fetchMock.mock.calls) {
      expect(String(url)).not.toContain("leadership");
      expect(String(init?.body ?? "")).not.toContain("SENTINEL-UI19");
    }
    expect(
      setItem.mock.calls.some(([, v]) => String(v).includes("SENTINEL-UI19")),
    ).toBe(false);
  });
});
