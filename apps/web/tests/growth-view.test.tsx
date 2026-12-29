import {
  cleanup,
  fireEvent,
  screen,
  waitFor,
  within,
} from "@testing-library/react";

import { GrowthView } from "../features/growth/growth-view";
import { toLines, type GrowthProfile } from "../lib/api/growth";
import { mockFetch, renderWithClient } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/growth",
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
});

const PROFILE: GrowthProfile = {
  chosenOpportunities: ["社内勉強会に参加する（合成）"],
  createdAt: "2026-12-10T00:00:00Z",
  experiences: ["小さな機能の追加（合成）", "テストの追加（合成）"],
  focus: ["レビューの観点を増やす（合成）"],
  supportMode: "structured_support",
  updatedAt: "2026-12-10T00:00:00Z",
};

const NOTE = "自分だけが読める記録です。評価・配置・集計にも使いません。";

function world(
  profile: GrowthProfile | null = PROFILE,
  extra: Record<string, unknown> = {},
  growth = true,
) {
  return mockFetch({
    "/api/growth/features": { growth },
    "/api/growth/me/export": {
      exportedAt: "2026-12-15T00:00:00Z",
      format: "growth-export-v1",
      profile,
    },
    "/api/growth/me/profile": { note: NOTE, profile, retentionDays: 365 },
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

describe("toLines", () => {
  it("drops blank lines and keeps a line that is written twice once", () => {
    expect(toLines(" a \n\n b\na\n  \n")).toEqual(["a", "b"]);
    expect(toLines("")).toEqual([]);
  });
});

describe("Growth Studio (UI-07)", () => {
  it("shows what the member wrote, who can read it and how long it is kept", async () => {
    world();
    renderWithClient(<GrowthView />);
    const form = await screen.findByTestId("growth-form");
    expect(within(form).getByLabelText(/いま取り組みたいこと/)).toHaveValue(
      "レビューの観点を増やす（合成）",
    );
    expect(within(form).getByLabelText(/これまでの経験/)).toHaveValue(
      "小さな機能の追加（合成）\nテストの追加（合成）",
    );
    expect(
      within(form).getByRole("radio", { name: /Structured Support/ }),
    ).toBeChecked();
    expect(screen.getByTestId("growth-note")).toHaveTextContent("自分だけ");
    expect(document.querySelector("main")).toHaveTextContent("365 日");
    expect(document.querySelector("main")).toHaveTextContent(
      "運用の手順で削除されます",
    );
    expect(document.querySelector("main")).toHaveTextContent(
      "保存し直すと、その日から数え直します",
    );
    expect(screen.queryByText(/まだ何も書かれていません/)).toBeNull();
  });

  it("names a line that is too long before saving (FR-GRW-03.6)", async () => {
    world();
    renderWithClient(<GrowthView />);
    const form = await screen.findByTestId("growth-form");
    fireEvent.change(within(form).getByLabelText(/これまでの経験/), {
      target: { value: `短い経験\n${"あ".repeat(201)}` },
    });
    expect(
      within(form).getByRole("button", { name: "保存する" }),
    ).toBeDisabled();
    expect(within(form).getByRole("alert")).toHaveTextContent(
      "これまでの経験の 2 行目が 201 字です（200 字まで）",
    );
    fireEvent.change(within(form).getByLabelText(/これまでの経験/), {
      target: { value: "あ".repeat(200) },
    });
    expect(
      within(form).getByRole("button", { name: "保存する" }),
    ).toBeEnabled();
  });

  it("has nothing that counts, scores, recommends, shares or compares", async () => {
    world();
    renderWithClient(<GrowthView />);
    await screen.findByTestId("growth-form");
    const text = document.querySelector("main")?.textContent ?? "";
    expect(text).not.toMatch(
      /%|％|スコア|順位|連続|達成|バッジ|共有|メンターと|チームと|上司に|おすすめです|あなたに合/,
    );
    expect(screen.queryByRole("checkbox")).toBeNull();
    expect(screen.queryByRole("progressbar")).toBeNull();
  });

  it("says that the mode is a choice for now and not a class of person", async () => {
    world();
    renderWithClient(<GrowthView />);
    await screen.findByTestId("growth-form");
    expect(document.querySelector("main")).toHaveTextContent(
      "人の分類ではなく",
    );
    expect(document.querySelector("main")).toHaveTextContent(
      "選ばなくても、評価や配置には使いません",
    );
    expect(screen.getAllByRole("radio")).toHaveLength(3);
  });

  it("says plainly that an empty profile is nothing to worry about", async () => {
    world(null);
    renderWithClient(<GrowthView />);
    expect(
      await screen.findByText(/まだ何も書かれていません。書かなくても/),
    ).toBeVisible();
    const form = screen.getByTestId("growth-form");
    expect(within(form).getByRole("radio", { name: /選ばない/ })).toBeChecked();
  });

  it("sends the lines as lists, trimmed, with no mode when none is chosen", async () => {
    const fetchMock = world(null, {
      "/api/growth/me/profile": (init?: RequestInit) =>
        init?.method === "PUT"
          ? PROFILE
          : { note: NOTE, profile: null, retentionDays: 365 },
    });
    renderWithClient(<GrowthView />);
    const form = await screen.findByTestId("growth-form");
    fireEvent.change(within(form).getByLabelText(/いま取り組みたいこと/), {
      target: { value: "  一つ目  \n\n二つ目\n一つ目" },
    });
    fireEvent.change(within(form).getByLabelText(/自分で選んだ学習機会/), {
      target: { value: "勉強会" },
    });
    fireEvent.click(within(form).getByRole("button", { name: "保存する" }));
    await waitFor(() =>
      expect(sent(fetchMock, "PUT", "/me/profile")).toBeTruthy(),
    );
    const init = sent(fetchMock, "PUT", "/me/profile")?.[1] as RequestInit;
    // the confirmation survives the reload of the profile that follows a save
    expect(await screen.findByText("保存しました。")).toBeVisible();
    expect(JSON.parse(String(init.body))).toEqual({
      chosenOpportunities: ["勉強会"],
      experiences: [],
      focus: ["一つ目", "二つ目"],
      supportMode: null,
    });
    const headers = init.headers as Record<string, string>;
    expect(headers["X-Growth-Role"]).toBe("member");
    expect(headers["X-Growth-Actor"]).toBe("member-demo-01");
  });

  it("sends the chosen mode", async () => {
    const fetchMock = world(null);
    renderWithClient(<GrowthView />);
    const form = await screen.findByTestId("growth-form");
    fireEvent.click(within(form).getByRole("radio", { name: /Challenge/ }));
    fireEvent.click(within(form).getByRole("button", { name: "保存する" }));
    await waitFor(() =>
      expect(sent(fetchMock, "PUT", "/me/profile")).toBeTruthy(),
    );
    const init = sent(fetchMock, "PUT", "/me/profile")?.[1] as RequestInit;
    expect(JSON.parse(String(init.body)).supportMode).toBe("challenge");
  });

  it("sends the other mode too, and sends none again when the choice is taken back", async () => {
    const fetchMock = world();
    renderWithClient(<GrowthView />);
    const form = await screen.findByTestId("growth-form");
    fireEvent.click(within(form).getByRole("radio", { name: /Structured/ }));
    fireEvent.click(within(form).getByRole("button", { name: "保存する" }));
    await waitFor(() =>
      expect(sent(fetchMock, "PUT", "/me/profile")).toBeTruthy(),
    );
    const first = sent(fetchMock, "PUT", "/me/profile")?.[1] as RequestInit;
    expect(JSON.parse(String(first.body)).supportMode).toBe(
      "structured_support",
    );
    fireEvent.click(within(form).getByRole("radio", { name: /選ばない/ }));
    fireEvent.click(within(form).getByRole("button", { name: "保存する" }));
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.filter(
          ([, init]) => (init as RequestInit | undefined)?.method === "PUT",
        ),
      ).toHaveLength(2),
    );
    const puts = fetchMock.mock.calls.filter(
      ([, init]) => (init as RequestInit | undefined)?.method === "PUT",
    );
    expect(
      JSON.parse(String((puts[1][1] as RequestInit).body)).supportMode,
    ).toBeNull();
  });

  it("stops a save that is over the stated limits, and says why", async () => {
    const fetchMock = world(null);
    renderWithClient(<GrowthView />);
    const form = await screen.findByTestId("growth-form");
    fireEvent.change(within(form).getByLabelText(/いま取り組みたいこと/), {
      target: { value: "a\nb\nc\nd\ne" },
    });
    expect(
      within(form).getByRole("button", { name: "保存する" }),
    ).toBeEnabled();
    fireEvent.change(within(form).getByLabelText(/いま取り組みたいこと/), {
      target: { value: "a\nb\nc\nd\ne\nf" },
    });
    expect(
      within(form).getByRole("button", { name: "保存する" }),
    ).toBeDisabled();
    expect(within(form).getByRole("alert")).toHaveTextContent("上限");
    expect(within(form).getByRole("alert")).toHaveTextContent(
      "いま取り組みたいことが 6 件です（5 件まで）",
    );
    fireEvent.change(within(form).getByLabelText(/いま取り組みたいこと/), {
      target: { value: "a" },
    });
    fireEvent.change(within(form).getByLabelText(/これまでの経験/), {
      target: { value: "1\n2\n3\n4\n5\n6\n7\n8\n9\n10\n11" },
    });
    expect(
      within(form).getByRole("button", { name: "保存する" }),
    ).toBeDisabled();
    fireEvent.change(within(form).getByLabelText(/これまでの経験/), {
      target: { value: "" },
    });
    fireEvent.change(within(form).getByLabelText(/自分で選んだ学習機会/), {
      target: { value: "1\n2\n3\n4\n5\n6\n7\n8\n9\n10\n11" },
    });
    expect(
      within(form).getByRole("button", { name: "保存する" }),
    ).toBeDisabled();
    expect(sent(fetchMock, "PUT", "/me/profile")).toBeUndefined();
  });

  it("deletes everything only after a second step", async () => {
    const fetchMock = world();
    renderWithClient(<GrowthView />);
    await screen.findByTestId("growth-form");
    const section = screen.getByRole("region", { name: "あなたのデータ" });
    fireEvent.click(
      within(section).getByRole("button", { name: "すべて削除" }),
    );
    expect(sent(fetchMock, "DELETE", "/me/profile")).toBeUndefined();
    fireEvent.click(within(section).getByRole("button", { name: "やめる" }));
    expect(sent(fetchMock, "DELETE", "/me/profile")).toBeUndefined();
    fireEvent.click(
      within(section).getByRole("button", { name: "すべて削除" }),
    );
    fireEvent.click(
      within(section).getByRole("button", { name: "すべて削除する" }),
    );
    await waitFor(() =>
      expect(sent(fetchMock, "DELETE", "/me/profile")).toBeTruthy(),
    );
  });

  it("offers to take everything out as one document", async () => {
    const fetchMock = world();
    vi.stubGlobal("URL", {
      ...URL,
      createObjectURL: () => "blob:x",
      revokeObjectURL: () => undefined,
    });
    renderWithClient(<GrowthView />);
    await screen.findByTestId("growth-form");
    fireEvent.click(
      screen.getByRole("button", { name: "すべてを書き出す（JSON）" }),
    );
    await waitFor(() =>
      expect(sent(fetchMock, "GET", "/me/export")).toBeTruthy(),
    );
  });

  it("does not show the profile when this deployment has not turned it on", async () => {
    const fetchMock = world(PROFILE, {}, false);
    renderWithClient(<GrowthView />);
    expect(await screen.findByText(/まだ有効になっていません/)).toBeVisible();
    expect(sent(fetchMock, "GET", "/me/profile")).toBeUndefined();
    expect(screen.queryByTestId("growth-form")).toBeNull();
  });

  it("shows a refusal as a refusal, without a retry", async () => {
    world(PROFILE, {
      "/api/growth/me/profile": new Response(
        JSON.stringify({ error: { code: "GROWTH_FORBIDDEN" } }),
        { status: 403 },
      ),
    });
    renderWithClient(<GrowthView />);
    expect(
      await screen.findByText("この操作は許可されていません。"),
    ).toBeVisible();
    expect(screen.queryByRole("button", { name: "再試行" })).toBeNull();
  });

  it("names the member it asks for, and a switch is the demo's own claim", async () => {
    window.sessionStorage.setItem("journal-actor", "member-demo-02");
    const fetchMock = world();
    renderWithClient(<GrowthView />);
    await screen.findByTestId("growth-form");
    const call = fetchMock.mock.calls.find(([url]) =>
      String(url).endsWith("/me/profile"),
    );
    expect(
      (call?.[1] as RequestInit).headers as Record<string, string>,
    ).toMatchObject({ "X-Growth-Actor": "member-demo-02" });
  });
});
