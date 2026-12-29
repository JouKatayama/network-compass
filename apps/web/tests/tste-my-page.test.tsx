import {
  cleanup,
  fireEvent,
  screen,
  waitFor,
  within,
} from "@testing-library/react";

import { MyPage } from "../features/tste/my-page";
import activity from "./fixtures/tste-me-activity-c.json";
import decisions from "./fixtures/tste-me-decisions-c.json";
import profileA from "./fixtures/tste-me-profile-a.json";
import profileC from "./fixtures/tste-me-profile-c.json";
import requestsA from "./fixtures/tste-me-requests-a.json";
import { DATASETS, mockFetch, renderWithClient, setRole } from "./tste-helpers";

vi.mock("next/navigation", () => ({
  usePathname: () => "/tste/me",
  useSearchParams: () => new URLSearchParams(),
}));

type Profile = typeof profileC;

function routes(profile: Profile, extra: Record<string, unknown> = {}) {
  return {
    "/api/people/me": new Response("{}", { status: 404 }),
    "/api/tste/datasets": { datasets: DATASETS.datasets },
    "/api/tste/me/profile": profile,
    "/api/tste/me/support-requests": requestsA,
    "/api/tste/me/decisions": decisions,
    "/api/tste/me/activity": activity,
    ...extra,
  };
}

async function open(
  profile: Profile = profileC,
  extra: Record<string, unknown> = {},
) {
  setRole("member", profile.personId);
  const fetchMock = mockFetch(routes(profile, extra));
  renderWithClient(<MyPage />);
  await screen.findByRole("heading", {
    name: "希望と働き方（Will / Career / Stretch）",
  });
  return fetchMock;
}

function bodyOf(
  fetchMock: ReturnType<typeof mockFetch>,
  suffix: string,
  method: string,
) {
  const call = fetchMock.mock.calls.find(
    ([url, init]) =>
      String(url).split("?")[0]?.endsWith(suffix) && init?.method === method,
  );
  return call ? JSON.parse(String(call[1]?.body)) : undefined;
}

afterEach(() => {
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
});

describe("MyPage — access", () => {
  it("asks for the member role and a personal ID, and fetches nothing before that", async () => {
    const fetchMock = mockFetch(routes(profileC));
    renderWithClient(<MyPage />);
    expect(await screen.findByRole("status")).toHaveTextContent(
      /メンバー本人を選び/,
    );
    expect(
      fetchMock.mock.calls.filter(([url]) => String(url).includes("/me/")),
    ).toHaveLength(0);
  });

  it("does not show the page to other roles even with an actor", async () => {
    setRole("pl", "p-c");
    const fetchMock = mockFetch(routes(profileC));
    renderWithClient(<MyPage />);
    expect(await screen.findByRole("status")).toHaveTextContent(
      /メンバー本人を選び/,
    );
    expect(
      fetchMock.mock.calls.filter(([url]) => String(url).includes("/me/")),
    ).toHaveLength(0);
  });

  it("explains a refusal without echoing server detail", async () => {
    setRole("member", "p-c");
    mockFetch(
      routes(profileC, {
        "/api/tste/me/profile": new Response(
          JSON.stringify({ error: { code: "TSTE_PERSON_NOT_FOUND" } }),
          {
            status: 404,
          },
        ),
      }),
    );
    renderWithClient(<MyPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "読み込みに失敗しました",
    );
  });
});

describe("MyPage — preferences", () => {
  it("shows the current state and the person's own text", async () => {
    await open();
    expect(
      screen.getByRole("region", { name: /希望と働き方/ }),
    ).toHaveTextContent("公開中");
    expect(
      (screen.getByLabelText("キャリアの希望") as HTMLTextAreaElement).value,
    ).toBe("AI設計の経験を積みたい");
    const prefs = screen.getByRole("region", { name: /希望と働き方/ });
    expect(within(prefs).getByLabelText("TEC-AIDESIGN")).toBeChecked();
    expect(screen.getByLabelText("同期の会議が必要")).toBeChecked();
    expect(
      screen.getByLabelText("チーム設計の候補比較に使うことを許可する"),
    ).toBeChecked();
  });

  it("states that not disclosing carries no disadvantage and that free text stays private", async () => {
    await open();
    expect(
      screen.getByText(/公開しなくても、配置案で不利になりません/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/あなた以外の誰にも表示されません/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        /健康・家庭の事情や、相談で話した内容は書かないでください/,
      ),
    ).toBeInTheDocument();
  });

  it("saves exactly what was entered", async () => {
    const fetchMock = await open(profileC, {
      "/api/tste/me/preferences": profileC,
    });
    fireEvent.change(screen.getByLabelText("キャリアの希望"), {
      target: { value: "設計を学びたい\n\nレビューを受けたい\n" },
    });
    const prefs = screen.getByRole("region", { name: /希望と働き方/ });
    fireEvent.click(within(prefs).getByLabelText("FNC-REQDEF"));
    fireEvent.click(screen.getByLabelText("出社での作業を希望"));
    fireEvent.change(screen.getByLabelText("希望するレビュー回数"), {
      target: { value: "2" },
    });
    fireEvent.change(screen.getByLabelText("公開の期限"), {
      target: { value: "2027-01-31" },
    });
    fireEvent.click(screen.getByRole("button", { name: "保存する" }));
    await waitFor(() =>
      expect(bodyOf(fetchMock, "/me/preferences", "PUT")).toBeDefined(),
    );
    expect(bodyOf(fetchMock, "/me/preferences", "PUT")).toEqual({
      careerGoals: ["設計を学びたい", "レビューを受けたい"],
      collaborationNeeds: ["sync_meeting_needed", "onsite_preferred"],
      datasetId: "demo-five",
      expiresAt: "2027-01-31",
      reviewTouchpointsPerWeek: 2,
      stretchSkillIds: ["TEC-AIDESIGN", "FNC-REQDEF"],
      useForComparison: true,
    });
  });

  it("sends nothing as disclosed unless the box is ticked", async () => {
    const fetchMock = await open(profileC, {
      "/api/tste/me/preferences": profileC,
    });
    fireEvent.click(
      screen.getByLabelText("チーム設計の候補比較に使うことを許可する"),
    );
    fireEvent.click(screen.getByRole("button", { name: "保存する" }));
    await waitFor(() =>
      expect(bodyOf(fetchMock, "/me/preferences", "PUT")).toBeDefined(),
    );
    expect(bodyOf(fetchMock, "/me/preferences", "PUT").useForComparison).toBe(
      false,
    );
  });

  it("withdraws on request and reflects the new state", async () => {
    const withdrawn = structuredClone(profileC);
    withdrawn.preferenceInEffect = false;
    withdrawn.preference = {
      ...withdrawn.preference!,
      revoked: true,
      disclosureScope: [],
    };
    const fetchMock = await open(profileC, {
      "/api/tste/me/preferences/revoke": withdrawn,
    });
    fireEvent.click(screen.getByRole("button", { name: "公開を撤回する" }));
    await waitFor(() =>
      expect(bodyOf(fetchMock, "/preferences/revoke", "POST")).toEqual({
        datasetId: "demo-five",
      }),
    );
    expect(
      await screen.findByText(/撤回済み（次の計算から使われません）/),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "公開を撤回する" }),
    ).toBeDisabled();
  });

  it("disables withdrawal when nothing has been declared", async () => {
    await open(profileA as unknown as Profile);
    expect(screen.getByText(/未設定（使われていません）/)).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "公開を撤回する" }),
    ).toBeDisabled();
  });

  it("shows a safe message when saving is refused", async () => {
    await open(profileC, {
      "/api/tste/me/preferences": new Response(
        JSON.stringify({
          error: { code: "TSTE_INVALID_REQUEST", message: "internal" },
        }),
        {
          status: 422,
        },
      ),
    });
    fireEvent.click(screen.getByRole("button", { name: "保存する" }));
    const alert = await screen.findByText("入力内容を確認してください。");
    expect(alert).not.toHaveTextContent("internal");
  });
});

describe("MyPage — support offers and requests", () => {
  it("lists my offers with their state and promised hours", async () => {
    await open(profileA as unknown as Profile);
    const section = screen.getByRole("region", { name: /支援できること/ });
    expect(section).toHaveTextContent("レビュー");
    expect(section).toHaveTextContent("TEC-AIDESIGN");
    expect(section).toHaveTextContent("上限 週3時間");
    expect(section).toHaveTextContent("依頼済み 2時間");
    expect(within(section).getAllByText("公開中").length).toBeGreaterThan(0);
  });

  it("registers a new offer", async () => {
    const fetchMock = await open(profileA as unknown as Profile, {
      "/api/tste/me/support-offers": profileA,
    });
    const section = screen.getByRole("region", { name: /支援できること/ });
    const register = within(section).getByRole("button", { name: "登録する" });
    expect(register).toBeDisabled();
    fireEvent.click(
      within(section).getByLabelText("FNC-REQDEF", { selector: "input" }),
    );
    fireEvent.change(within(section).getByLabelText("支援の種類"), {
      target: { value: "mentor" },
    });
    fireEvent.change(within(section).getByLabelText("上限"), {
      target: { value: "1.5" },
    });
    expect(register).toBeEnabled();
    fireEvent.click(register);
    await waitFor(() =>
      expect(bodyOf(fetchMock, "/me/support-offers", "POST")).toBeDefined(),
    );
    expect(bodyOf(fetchMock, "/me/support-offers", "POST")).toEqual({
      // Off unless the person turns it on (ADR-024).
      allowReviewSlots: false,
      datasetId: "demo-five",
      expiresAt: null,
      maxHoursPerWeek: 1.5,
      skillIds: ["FNC-REQDEF"],
      supportType: "mentor",
    });
  });

  it("changes an offer with what it says now filled in, and can back out (FR-TSTE-11.7)", async () => {
    const fetchMock = await open(profileA as unknown as Profile, {
      "/api/tste/me/support-offers/offer-a-ai-review": profileA,
    });
    const section = screen.getByRole("region", { name: /支援できること/ });
    fireEvent.click(
      within(section).getByRole("button", {
        name: /^変更する（レビュー・TEC-AIDESIGN）/,
      }),
    );
    expect(within(section).getByText("支援の内容を変える")).toBeVisible();
    expect(
      within(section).getByLabelText("TEC-AIDESIGN", { selector: "input" }),
    ).toBeChecked();
    expect(within(section).getByLabelText("上限")).toHaveValue("3");
    expect(section).toHaveTextContent("依頼済みの時間");
    fireEvent.change(within(section).getByLabelText("上限"), {
      target: { value: "4" },
    });
    fireEvent.click(
      within(section).getByRole("button", { name: "変更を保存する" }),
    );
    await waitFor(() =>
      expect(
        bodyOf(fetchMock, "/support-offers/offer-a-ai-review", "PUT"),
      ).toEqual({
        allowReviewSlots: false,
        datasetId: "demo-five",
        expiresAt: null,
        maxHoursPerWeek: 4,
        skillIds: ["TEC-AIDESIGN"],
        supportType: "review",
      }),
    );
    await waitFor(() =>
      expect(within(section).getByText("支援を登録する")).toBeVisible(),
    );
    expect(bodyOf(fetchMock, "/me/support-offers", "POST")).toBeUndefined();
  });

  it("backs out of a change without sending anything", async () => {
    const fetchMock = await open(profileA as unknown as Profile);
    const section = screen.getByRole("region", { name: /支援できること/ });
    fireEvent.click(
      within(section).getByRole("button", { name: /^変更する（レビュー/ }),
    );
    fireEvent.click(within(section).getByRole("button", { name: "やめる" }));
    expect(within(section).getByText("支援を登録する")).toBeVisible();
    expect(
      within(section).getByRole("button", { name: "登録する" }),
    ).toBeDisabled();
    expect(
      fetchMock.mock.calls.some(([, init]) => init?.method === "PUT"),
    ).toBe(false);
  });

  it("withdraws an offer", async () => {
    const fetchMock = await open(profileA as unknown as Profile, {
      "*/revoke": profileA,
    });
    const offerId = profileA.offers[0]!.offer.offerId;
    fireEvent.click(
      screen.getByRole("button", {
        name: /^撤回する（レビュー・TEC-AIDESIGN）/,
      }),
    );
    await waitFor(() =>
      expect(
        bodyOf(fetchMock, `/support-offers/${offerId}/revoke`, "POST"),
      ).toEqual({
        datasetId: "demo-five",
      }),
    );
  });

  it("shows a request with its role, project, hours and lets me accept or decline", async () => {
    const accepted = {
      ...requestsA.requests[0]!,
      acceptanceStatus: "accepted",
    };
    const fetchMock = await open(profileA as unknown as Profile, {
      "*/answer": accepted,
    });
    const section = screen.getByRole("region", {
      name: "あなたへの支援の依頼",
    });
    expect(section).toHaveTextContent("福祉AI導入PoV（架空） / AI設計");
    expect(section).toHaveTextContent("週2時間");
    expect(section).toHaveTextContent("返事待ち");
    expect(
      within(section).getByRole("button", { name: "辞退する" }),
    ).toBeInTheDocument();
    fireEvent.click(within(section).getByRole("button", { name: "承諾する" }));
    await waitFor(() => {
      const call = fetchMock.mock.calls.find(([url]) =>
        String(url).endsWith("/answer"),
      );
      expect(JSON.parse(String(call?.[1]?.body))).toEqual({
        response: "accept",
      });
    });
  });

  it("hides the answer buttons once a request has been answered, and offers to take an acceptance back", async () => {
    const answered = {
      requests: [
        {
          ...requestsA.requests[0]!,
          acceptanceStatus: "accepted",
          revision: 2,
          state: "accepted",
        },
      ],
    };
    const fetchMock = await open(profileA as unknown as Profile, {
      "/api/tste/me/support-requests": answered,
    });
    const section = screen.getByRole("region", {
      name: "あなたへの支援の依頼",
    });
    expect(section).toHaveTextContent("承諾済み");
    expect(
      within(section).queryByRole("button", { name: "承諾する" }),
    ).toBeNull();
    // ADR-024: the person may take back their own acceptance, sent with the revision shown.
    fireEvent.click(
      within(section).getByRole("button", { name: "承諾を取り消す" }),
    );
    await waitFor(() =>
      expect(bodyOf(fetchMock, "/revoke", "POST")).toEqual({
        expectedRevision: 2,
      }),
    );
  });

  it("shows a taken-back acceptance and an expired request without buttons", async () => {
    for (const state of ["revoked", "expired", "declined"] as const) {
      cleanup();
      await open(profileA as unknown as Profile, {
        "/api/tste/me/support-requests": {
          requests: [{ ...requestsA.requests[0]!, state }],
        },
      });
      const section = screen.getByRole("region", {
        name: "あなたへの支援の依頼",
      });
      expect(section).toHaveTextContent(
        {
          declined: "辞退",
          expired: "期限切れ",
          revoked: "承諾を取り消しました",
        }[state],
      );
      expect(within(section).queryByRole("button")).toBeNull();
    }
  });

  it("lets the person confirm a slot's time separately when accepting", async () => {
    const withSlot = {
      requests: [
        {
          ...requestsA.requests[0]!,
          revision: 1,
          slot: {
            cycleId: "SYN-2027-W03",
            minutes: 120,
            partId: "A-P",
            start: "2027-01-19T04:00:00Z",
          },
          state: "pending",
        },
      ],
    };
    const fetchMock = await open(profileA as unknown as Profile, {
      "/api/tste/me/support-requests": withSlot,
    });
    const section = screen.getByRole("region", {
      name: "あなたへの支援の依頼",
    });
    expect(section).toHaveTextContent("120分");
    fireEvent.click(
      within(section).getByRole("button", {
        name: "承諾し、この時間が空いていることも確認する",
      }),
    );
    await waitFor(() =>
      expect(bodyOf(fetchMock, "/answer", "POST")).toEqual({
        confirmSlot: true,
        expectedRevision: 1,
        response: "accept",
      }),
    );
  });

  it("shows what a request is for and by when, and no buttons once the sender took it back", async () => {
    const withdrawn = {
      requests: [
        {
          ...requestsA.requests[0]!,
          neededBy: "2026-12-01",
          purpose: "kickoff",
          withdrawnAt: "2026-11-10T01:00:00Z",
        },
      ],
    };
    await open(profileA as unknown as Profile, {
      "/api/tste/me/support-requests": withdrawn,
    });
    const section = screen.getByRole("region", {
      name: "あなたへの支援の依頼",
    });
    expect(section).toHaveTextContent(
      "目的: 立ち上げの支援・2026-12-01 までに",
    );
    expect(section).toHaveTextContent("依頼者が取り消しました");
    expect(section).not.toHaveTextContent("返事待ち");
    expect(within(section).queryByRole("button")).toBeNull();
  });

  it("never shows the requester's name or anyone else's", async () => {
    await open(profileA as unknown as Profile);
    const text =
      screen.getByRole("region", { name: "あなたへの支援の依頼" })
        .textContent ?? "";
    expect(text).not.toMatch(/Bさん|Cさん|Dさん|Eさん/);
  });
});

describe("MyPage — recommendations and my own activity", () => {
  it("shows only my own roles and answers for my own slot", async () => {
    const answered = structuredClone(decisions.decisions[0]!);
    const fetchMock = await open(profileC, { "*/confirmations": answered });
    const section = screen.getByRole("region", { name: "あなたが関わる推薦" });
    expect(section).toHaveTextContent("あなたの担当: 顧客調整、QA");
    expect(section).toHaveTextContent("全体の状況: 確認待ち");
    expect(section.textContent).not.toMatch(/Aさん|Bさん|Dさん|Eさん/);
    fireEvent.click(within(section).getByRole("button", { name: "確認する" }));
    await waitFor(() => {
      const call = fetchMock.mock.calls.find(([url]) =>
        String(url).endsWith("/confirmations"),
      );
      expect(JSON.parse(String(call?.[1]?.body))).toEqual({
        response: "confirm",
        slot: "member:p-c",
      });
    });
  });

  it("says plainly that recommendations are records, not placements", async () => {
    await open();
    expect(
      screen.getByText(/人事・Staffing システムには反映されません/),
    ).toBeInTheDocument();
  });

  it("lists my own actions and is honest that who viewed me is not covered yet", async () => {
    await open();
    const section = screen.getByRole("region", { name: "自分の操作の履歴" });
    expect(within(section).getAllByRole("listitem").length).toBe(
      activity.events.length,
    );
    expect(section).toHaveTextContent(
      "他の人があなたの情報を見た履歴は、今後の対応です",
    );
  });
});

describe("MyPage — what the history says", () => {
  const events = [
    ["e1", "save_preference", "allowed"],
    ["e2", "revoke_preference", "allowed"],
    ["e3", "answer:accept", "allowed"],
    ["e4", "view_profile", "allowed"],
    ["e5", "some_future_code", "allowed"],
    ["e6", null, "denied"],
  ].map(([eventId, detail, outcome]) => ({
    action: "manage_own_inputs",
    actorId: "p-c",
    actorRole: "member",
    detail,
    eventId,
    occurredAt: "2026-11-16T04:00:00Z",
    outcome,
    runId: null,
    targetId: null,
  }));

  it("names each action instead of repeating the same label", async () => {
    await open(profileC, { "/api/tste/me/activity": { events } });
    const section = screen.getByRole("region", { name: "自分の操作の履歴" });
    const text = within(section)
      .getAllByRole("listitem")
      .map((li) => li.textContent ?? "");
    expect(text[0]).toContain("希望を保存");
    expect(text[1]).toContain("希望の公開を撤回");
    expect(text[2]).toContain("支援の依頼を承諾");
    expect(text[3]).toContain("自分の情報を表示");
    expect(new Set(text.slice(0, 4).map((t) => t.split("・")[1])).size).toBe(4);
  });

  it("falls back to the general label for an unknown code and marks a refusal", async () => {
    await open(profileC, { "/api/tste/me/activity": { events } });
    const items = within(
      screen.getByRole("region", { name: "自分の操作の履歴" }),
    ).getAllByRole("listitem");
    expect(items[4]).toHaveTextContent("自分の希望・支援の管理");
    expect(items[5]).toHaveTextContent("許可されませんでした");
  });
});

describe("MyPage — the withdraw button", () => {
  it("has an accessible name that starts with its visible text", async () => {
    await open(profileA as unknown as Profile);
    const button = screen.getByRole("button", {
      name: /撤回する（レビュー・TEC-AIDESIGN）/,
    });
    expect(button.textContent).toBe("撤回する");
    expect(button.getAttribute("aria-label")?.startsWith("撤回する")).toBe(
      true,
    );
  });
});

describe("MyPage — my own activity in words", () => {
  it("says what each action was instead of one broad label", async () => {
    await open();
    const section = screen.getByRole("region", { name: "自分の操作の履歴" });
    expect(section).toHaveTextContent("希望を保存");
    expect(section).toHaveTextContent("自分の情報を表示");
    expect(section).toHaveTextContent("自分が関わる推薦を表示");
    expect(section.textContent).not.toMatch(/view_|save_|manage_own_inputs/);
  });

  it("labels the withdraw button by the support it withdraws, not by an internal id", async () => {
    await open(profileA as unknown as Profile);
    expect(
      screen.getByRole("button", {
        name: /^撤回する（レビュー・TEC-AIDESIGN）/,
      }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /offer-/ })).toBeNull();
  });
});

describe("MyPage — while data is still loading", () => {
  it("does not claim there is nothing before the lists have arrived", async () => {
    setRole("member", "p-a");
    const base = mockFetch(routes(profileA as unknown as Profile));
    vi.stubGlobal("fetch", (url: RequestInfo | URL, init?: RequestInit) =>
      /\/me\/(support-requests|decisions|activity)/.test(String(url))
        ? new Promise<Response>(() => {})
        : base(url, init),
    );
    renderWithClient(<MyPage />);
    await screen.findByRole("heading", {
      name: "希望と働き方（Will / Career / Stretch）",
    });
    for (const name of [
      "あなたへの支援の依頼",
      "あなたが関わる推薦",
      "自分の操作の履歴",
    ]) {
      const section = screen.getByRole("region", { name });
      expect(section).toHaveTextContent("読み込み中…");
    }
    expect(screen.queryByText("依頼はありません。")).toBeNull();
    expect(screen.queryByText("記録はまだありません。")).toBeNull();
    expect(screen.queryByText("あなたが関わる推薦はありません。")).toBeNull();
  });
});
