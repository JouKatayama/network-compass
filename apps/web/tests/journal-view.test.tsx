import {
  cleanup,
  fireEvent,
  screen,
  waitFor,
  within,
} from "@testing-library/react";

import { JournalView, localDay } from "../features/journal/journal-view";
import type { JournalEntry, JournalList } from "../lib/api/journal";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/growth/journal",
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
});

const ID_A = "jr-aaaaaaaaaaaaaaaa";
const ID_B = "jr-bbbbbbbbbbbbbbbb";

function entry(
  entryId: string,
  entryOn: string,
  learned: string,
  nextStep: string | null = null,
): JournalEntry {
  return {
    createdAt: "2026-12-10T00:00:00Z",
    entryId,
    entryOn,
    learned,
    nextStep,
    updatedAt: "2026-12-10T00:00:00Z",
  };
}

const LIST: JournalList = {
  entries: [
    entry(ID_B, "2026-12-09", "二つ目の学び（合成）", "次の一歩（合成）"),
    entry(ID_A, "2026-12-01", "一つ目の学び（合成）"),
  ],
  maxEntries: 500,
  note: "自分だけが読める記録です。評価・配置・集計にも使いません。",
  retentionDays: 365,
};

function world(extra: Record<string, unknown> = {}, journal = true) {
  return mockFetch({
    "/api/journal/features": { journal },
    "/api/journal/me/entries": LIST,
    "/api/journal/me/export": {
      entries: LIST.entries,
      exportedAt: "2026-12-15T00:00:00Z",
      format: "journal-export-v1",
    },
    "/api/people/me": { displayName: "T", personId: "x" },
    ...extra,
  });
}

const sent = (
  fetchMock: ReturnType<typeof world>,
  method: string,
  tail: string,
) =>
  fetchMock.mock.calls.find(
    ([url, init]) =>
      String(url).endsWith(tail) &&
      ((init as RequestInit | undefined)?.method ?? "GET") === method,
  );

describe("Learning Journal (UI-33)", () => {
  it("shows the member's entries newest first, with who can read them and how long they are kept", async () => {
    world();
    renderWithClient(<JournalView />);
    const entries = await screen.findAllByTestId("journal-entry");
    expect(entries).toHaveLength(2);
    expect(entries[0]).toHaveTextContent("二つ目の学び（合成）");
    expect(entries[0]).toHaveTextContent("次の一歩（合成）");
    expect(entries[1]).toHaveTextContent("2026-12-01");
    expect(screen.getByTestId("journal-note")).toHaveTextContent("自分だけ");
    expect(document.querySelector("main")).toHaveTextContent("365 日");
    expect(document.querySelector("main")).toHaveTextContent(
      "書き直すとその日から数え直します",
    );
    expect(document.querySelector("main")).toHaveTextContent("500 件まで");
  });

  it("has nothing that counts, scores, shares or compares", async () => {
    world();
    renderWithClient(<JournalView />);
    await screen.findAllByTestId("journal-entry");
    const text = document.querySelector("main")?.textContent ?? "";
    expect(text).not.toMatch(
      /%|％|スコア|順位|連続|達成|バッジ|共有|メンター|チームと|上司に/,
    );
    expect(screen.queryByRole("checkbox")).toBeNull();
  });

  it("says plainly that an empty journal is nothing to worry about", async () => {
    world({ "/api/journal/me/entries": { ...LIST, entries: [] } });
    renderWithClient(<JournalView />);
    expect(
      await screen.findByText(/まだ記録はありません。書かなくても/),
    ).toBeVisible();
  });

  it("sends what was written for the member alone, leaving a blank next step out", async () => {
    const fetchMock = world({
      "/api/journal/me/entries": (init?: RequestInit) =>
        init?.method === "POST" ? entry(ID_A, "2026-12-15", "x") : LIST,
    });
    renderWithClient(<JournalView />);
    await screen.findAllByTestId("journal-entry");
    const form = screen.getByTestId("journal-form");
    fireEvent.change(within(form).getByLabelText("日付"), {
      target: { value: "2026-12-14" },
    });
    fireEvent.change(within(form).getByLabelText("学んだこと"), {
      target: { value: "  新しい学び  " },
    });
    fireEvent.click(within(form).getByRole("button", { name: "記録する" }));
    await waitFor(() =>
      expect(sent(fetchMock, "POST", "/me/entries")).toBeTruthy(),
    );
    const init = sent(fetchMock, "POST", "/me/entries")?.[1] as RequestInit;
    expect(JSON.parse(String(init.body))).toEqual({
      entryOn: "2026-12-14",
      learned: "新しい学び",
    });
    const headers = init.headers as Record<string, string>;
    expect(headers["X-Journal-Role"]).toBe("member");
    expect(headers["X-Journal-Actor"]).toBe("member-demo-01");
  });

  it("will not send an empty entry", async () => {
    world();
    renderWithClient(<JournalView />);
    await screen.findAllByTestId("journal-entry");
    expect(
      within(screen.getByTestId("journal-form")).getByRole("button", {
        name: "記録する",
      }),
    ).toBeDisabled();
  });

  it("changes an entry in place, to that entry's own address", async () => {
    const fetchMock = world({
      [`/api/journal/me/entries/${ID_B}`]: entry(ID_B, "2026-12-09", "直した"),
    });
    renderWithClient(<JournalView />);
    const entries = await screen.findAllByTestId("journal-entry");
    fireEvent.click(within(entries[0]).getByRole("button", { name: "直す" }));
    const form = screen.getByTestId("journal-form");
    expect(within(form).getByLabelText("学んだこと")).toHaveValue(
      "二つ目の学び（合成）",
    );
    fireEvent.change(within(form).getByLabelText("学んだこと"), {
      target: { value: "直した" },
    });
    fireEvent.click(
      within(form).getByRole("button", { name: "変更を保存する" }),
    );
    await waitFor(() =>
      expect(sent(fetchMock, "PUT", `/me/entries/${ID_B}`)).toBeTruthy(),
    );
  });

  it("deletes one entry only after a second step, and all of them the same way", async () => {
    const fetchMock = world();
    renderWithClient(<JournalView />);
    const entries = await screen.findAllByTestId("journal-entry");
    fireEvent.click(within(entries[1]).getByRole("button", { name: "削除" }));
    expect(sent(fetchMock, "DELETE", `/me/entries/${ID_A}`)).toBeUndefined();
    fireEvent.click(within(entries[1]).getByRole("button", { name: "やめる" }));
    expect(sent(fetchMock, "DELETE", `/me/entries/${ID_A}`)).toBeUndefined();
    fireEvent.click(within(entries[1]).getByRole("button", { name: "削除" }));
    fireEvent.click(
      within(entries[1]).getByRole("button", { name: "削除する" }),
    );
    await waitFor(() =>
      expect(sent(fetchMock, "DELETE", `/me/entries/${ID_A}`)).toBeTruthy(),
    );

    const section = screen.getByRole("region", { name: "あなたのデータ" });
    fireEvent.click(
      within(section).getByRole("button", { name: "すべて削除" }),
    );
    expect(
      sent(fetchMock, "DELETE", "/api/journal/me/entries"),
    ).toBeUndefined();
    fireEvent.click(
      within(section).getByRole("button", { name: "すべて削除する" }),
    );
    await waitFor(() =>
      expect(sent(fetchMock, "DELETE", "/api/journal/me/entries")).toBeTruthy(),
    );
  });

  it("lets the member take everything out as one file", async () => {
    const click = vi.fn();
    vi.stubGlobal("URL", {
      createObjectURL: vi.fn(() => "blob:x"),
      revokeObjectURL: vi.fn(),
    });
    const original = document.createElement.bind(document);
    vi.spyOn(document, "createElement").mockImplementation((tag: string) => {
      const el = original(tag);
      if (tag === "a") el.click = click;
      return el;
    });
    const fetchMock = world();
    renderWithClient(<JournalView />);
    await screen.findAllByTestId("journal-entry");
    fireEvent.click(
      screen.getByRole("button", { name: "すべてを書き出す（JSON）" }),
    );
    await waitFor(() => expect(click).toHaveBeenCalled());
    expect(sent(fetchMock, "GET", "/me/export")).toBeTruthy();
  });

  it("says it is off when it is off, and asks for no entries", async () => {
    const fetchMock = world({}, false);
    renderWithClient(<JournalView />);
    expect(
      await screen.findByText(/学びのジャーナルはまだ有効になっていません/),
    ).toBeVisible();
    expect(
      fetchMock.mock.calls.some(([u]) => String(u).includes("/me/entries")),
    ).toBe(false);
  });

  it("shows a safe message and a retry on a failure, and no retry on a refusal", async () => {
    world({ "/api/journal/me/entries": new Response("{}", { status: 500 }) });
    const { unmount } = renderWithClient(<JournalView />);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "読み込みに失敗しました",
    );
    expect(screen.getByRole("button", { name: "再試行" })).toBeVisible();
    unmount();
    world({
      "/api/journal/me/entries": new Response(
        JSON.stringify({ error: { code: "JOURNAL_FORBIDDEN" } }),
        { headers: { "content-type": "application/json" }, status: 403 },
      ),
    });
    renderWithClient(<JournalView />);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "許可されていません",
    );
    expect(screen.queryByRole("button", { name: "再試行" })).toBeNull();
  });

  it("explains the entry limit in words when the server says it is reached", async () => {
    world({
      "/api/journal/me/entries": (init?: RequestInit) =>
        init?.method === "POST"
          ? new Response(
              JSON.stringify({ error: { code: "JOURNAL_LIMIT_REACHED" } }),
              {
                headers: { "content-type": "application/json" },
                status: 409,
              },
            )
          : LIST,
    });
    renderWithClient(<JournalView />);
    await screen.findAllByTestId("journal-entry");
    const form = screen.getByTestId("journal-form");
    fireEvent.change(within(form).getByLabelText("学んだこと"), {
      target: { value: "また一つ" },
    });
    fireEvent.click(within(form).getByRole("button", { name: "記録する" }));
    expect(await within(form).findByRole("alert")).toHaveTextContent(
      "500 件まで",
    );
  });
});

describe("localDay", () => {
  it("is the day on the user's own clock, also in the hours UTC is still on the day before", () => {
    expect(localDay(new Date(2026, 11, 29, 0, 30))).toBe("2026-12-29");
    expect(localDay(new Date(2026, 11, 29, 8, 59))).toBe("2026-12-29");
    expect(localDay(new Date(2026, 0, 5, 23, 59))).toBe("2026-01-05");
  });
});
