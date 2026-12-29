import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";

import { CommunicationBridge } from "../features/collaboration/communication-bridge";
import {
  EMPTY_FIELDS,
  FIELD_MAX,
  TEMPLATES,
  composeDraft,
  hasContent,
} from "../features/collaboration/compose";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/collaboration/communication",
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

const byId = (id: string) => TEMPLATES.find((t) => t.id === id)!;

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  window.sessionStorage.clear();
  window.localStorage.clear();
});

describe("composeDraft", () => {
  it("uses only the filled fields of the template, in its order, with labels", () => {
    const draft = composeDraft(byId("request"), "manager", {
      ...EMPTY_FIELDS,
      deadline: "2026-12-24",
      outcome: "レビュー観点の一覧",
      purpose: "設計レビューの準備",
      unknowns: "このテンプレートは使わない欄",
    });
    expect(draft).toBe(
      [
        "お疲れさまです。",
        "お願いがあります。",
        "",
        "【目的】",
        "設計レビューの準備",
        "",
        "【期待する結果】",
        "レビュー観点の一覧",
        "",
        "【期限】2026-12-24",
        "",
        "よろしくお願いします。",
      ].join("\n"),
    );
  });

  it("turns several lines into a list and drops blank lines", () => {
    const draft = composeDraft(byId("share"), "stakeholder", {
      ...EMPTY_FIELDS,
      facts: "A は終わった\n\n  B は来週  \n",
    });
    expect(draft).toContain("お世話になっております。");
    expect(draft).toContain("【事実】\n・A は終わった\n・B は来週");
  });

  it("is the same for the same input", () => {
    const fields = { ...EMPTY_FIELDS, purpose: "x" };
    expect(composeDraft(byId("consult"), "member", fields)).toBe(
      composeDraft(byId("consult"), "member", fields),
    );
  });

  it("has content only when a field the template uses is filled", () => {
    expect(hasContent(byId("share"), EMPTY_FIELDS)).toBe(false);
    expect(
      hasContent(byId("share"), { ...EMPTY_FIELDS, alternatives: "x" }),
    ).toBe(false);
    expect(
      hasContent(byId("consult"), { ...EMPTY_FIELDS, alternatives: "x" }),
    ).toBe(true);
    expect(hasContent(byId("share"), { ...EMPTY_FIELDS, purpose: "  " })).toBe(
      false,
    );
  });
});

function open() {
  const fetchMock = mockFetch({});
  renderWithClient(<CommunicationBridge />);
  return fetchMock;
}

const type = (label: string, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });

describe("CommunicationBridge", () => {
  it("shows a draft only once something is written, and copies it only after the check", async () => {
    const writeText = vi.fn<(text: string) => Promise<void>>(
      async () => undefined,
    );
    vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText } });
    open();
    expect(screen.getByTestId("comm-empty")).toBeInTheDocument();
    const copy = screen.getByRole("button", { name: "下書きをコピー" });
    expect(copy).toBeDisabled();
    expect(
      screen.getByRole("checkbox", { name: /自分で確かめました/ }),
    ).toBeDisabled();

    type("目的", "週次の共有");
    expect(screen.getByTestId("comm-draft")).toHaveTextContent(
      "【目的】 週次の共有",
    );
    expect(copy).toBeDisabled();
    fireEvent.click(
      screen.getByRole("checkbox", { name: /自分で確かめました/ }),
    );
    expect(copy).toBeEnabled();
    fireEvent.click(copy);
    await waitFor(() => expect(writeText).toHaveBeenCalledTimes(1));
    expect(writeText.mock.calls[0]![0]).toContain("週次の共有");
    expect(await screen.findByRole("status")).toHaveTextContent(
      "コピーしました",
    );
    // Changing who it is for takes back both the check and "copied" (FR-DRF-02.5).
    fireEvent.change(screen.getByLabelText("宛先の種類"), {
      target: {
        value: (screen.getByLabelText("宛先の種類") as HTMLSelectElement)
          .options[1]!.value,
      },
    });
    expect(screen.queryByText("コピーしました")).toBeNull();
    expect(
      screen.getByRole("checkbox", { name: /自分で確かめました/ }),
    ).not.toBeChecked();
  });

  it("asks for the check again after the text changes", () => {
    open();
    type("目的", "a");
    const check = screen.getByRole("checkbox", { name: /自分で確かめました/ });
    fireEvent.click(check);
    expect(check).toBeChecked();
    type("目的", "ab");
    expect(check).not.toBeChecked();
    expect(
      screen.getByRole("button", { name: "下書きをコピー" }),
    ).toBeDisabled();
  });

  it("says so when the copy fails", async () => {
    vi.stubGlobal("navigator", {
      ...navigator,
      clipboard: {
        writeText: vi.fn(async () => Promise.reject(new Error("no"))),
      },
    });
    open();
    type("目的", "a");
    fireEvent.click(
      screen.getByRole("checkbox", { name: /自分で確かめました/ }),
    );
    fireEvent.click(screen.getByRole("button", { name: "下書きをコピー" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("手でコピー");
  });

  it("switches the fields with the template, and clears them", () => {
    open();
    expect(screen.queryByLabelText("選べる案")).toBeNull();
    fireEvent.click(screen.getByRole("radio", { name: "判断の相談" }));
    expect(screen.getByLabelText("選べる案")).toBeInTheDocument();
    type("選べる案", "案A\n案B");
    expect(screen.getByTestId("comm-draft")).toHaveTextContent("・案A ・案B");
    fireEvent.click(screen.getByRole("button", { name: "消す" }));
    expect(screen.getByLabelText("選べる案")).toHaveValue("");
    expect(screen.getByTestId("comm-empty")).toBeInTheDocument();
  });

  it("caps each field and shows the count", () => {
    open();
    type("目的", "あ".repeat(FIELD_MAX + 20));
    expect(
      (screen.getByLabelText("目的") as HTMLTextAreaElement).value,
    ).toHaveLength(FIELD_MAX);
    expect(screen.getByText(`${FIELD_MAX}/${FIELD_MAX}`)).toBeInTheDocument();
  });

  it("names the recipient by kind only, never a person", () => {
    open();
    const options = Array.from(
      (screen.getByLabelText("宛先の種類") as HTMLSelectElement).options,
    ).map((o) => o.textContent);
    expect(options).toEqual(["チームのメンバー", "上司", "関係者"]);
    fireEvent.change(screen.getByLabelText("宛先の種類"), {
      target: { value: "stakeholder" },
    });
    type("目的", "a");
    expect(screen.getByTestId("comm-draft")).toHaveTextContent(
      "お世話になっております。",
    );
  });

  it("sends nothing to a server and keeps nothing in the browser", async () => {
    const setItem = vi.spyOn(Storage.prototype, "setItem");
    const fetchMock = open();
    type("目的", "SENTINEL-UI24");
    type("事実", "SENTINEL-UI24");
    fireEvent.click(
      screen.getByRole("checkbox", { name: /自分で確かめました/ }),
    );
    await new Promise((resolve) => setTimeout(resolve, 30));
    for (const [url, init] of fetchMock.mock.calls) {
      expect(String(url)).not.toContain("collaboration");
      expect(String(init?.body ?? "")).not.toContain("SENTINEL-UI24");
    }
    expect(
      setItem.mock.calls.some(([, value]) =>
        String(value).includes("SENTINEL-UI24"),
      ),
    ).toBe(false);
  });

  it("is labelled as a template draft, warns about sensitive content, and has no AI, tone or send", () => {
    open();
    expect(
      screen.getByText(/テンプレートによる下書き（AI は使っていません）/),
    ).toBeInTheDocument();
    expect(screen.getByTestId("comm-sensitive")).toHaveTextContent("公式窓口");
    const text = document.body.textContent ?? "";
    expect(text).not.toMatch(/CA-AI|トーン|送信する|下書きとして保存/);
    expect(screen.queryByRole("button", { name: /送信|保存/ })).toBeNull();
  });
});
