import { fireEvent, render, screen } from "@testing-library/react";

import { TsteNav } from "../features/tste/tste-nav";
import {
  TsteApiError,
  fetchTsteDatasets,
  getTsteActor,
  getTsteRole,
  setTsteIdentity,
  tsteErrorText,
} from "../lib/api/tste";
import { mockFetch } from "./tste-helpers";

afterEach(() => {
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
});

describe("TSTE role identity", () => {
  it("defaults to PL and remembers a switch for the session", () => {
    expect(getTsteRole()).toBe("pl");
    setTsteIdentity("staffing", " s-1 ");
    expect(getTsteRole()).toBe("staffing");
    expect(getTsteActor()).toBe("s-1");
  });

  it("ignores an unknown stored role", () => {
    window.sessionStorage.setItem("tste-role", "ceo");
    expect(getTsteRole()).toBe("pl");
  });

  it("sends the role and actor with every request", async () => {
    setTsteIdentity("member", "p-c");
    const fetchMock = mockFetch({ "/api/tste/datasets": { datasets: [] } });
    await fetchTsteDatasets();
    expect(fetchMock.mock.calls[0]?.[1]?.headers).toMatchObject({
      "X-TSTE-Actor": "p-c",
      "X-TSTE-Role": "member",
    });
  });

  it("omits the actor header when none is set", async () => {
    const fetchMock = mockFetch({ "/api/tste/datasets": { datasets: [] } });
    await fetchTsteDatasets();
    const headers = fetchMock.mock.calls[0]?.[1]?.headers as Record<
      string,
      string
    >;
    expect(headers["X-TSTE-Role"]).toBe("pl");
    expect("X-TSTE-Actor" in headers).toBe(false);
  });

  it("raises a typed error carrying the status and the error code", async () => {
    mockFetch({
      "/api/tste/datasets": new Response(
        JSON.stringify({ error: { code: "TSTE_FORBIDDEN" } }),
        {
          status: 403,
        },
      ),
    });
    const error = await fetchTsteDatasets().catch((e: unknown) => e);
    expect(error).toBeInstanceOf(TsteApiError);
    expect(error).toMatchObject({ code: "TSTE_FORBIDDEN", status: 403 });
  });

  it("maps errors to safe, specific text and falls back otherwise", () => {
    expect(
      tsteErrorText(new TsteApiError("x", 403, "TSTE_FORBIDDEN"), "f"),
    ).toMatch(/許可されていません/);
    expect(
      tsteErrorText(new TsteApiError("x", 422, "TSTE_DECISION_BLOCKED"), "f"),
    ).toMatch(/必須条件/);
    expect(tsteErrorText(new TsteApiError("x", 422, null), "f")).toMatch(
      /入力内容/,
    );
    expect(tsteErrorText(new TsteApiError("x", 401, null), "f")).toMatch(
      /ロール/,
    );
    expect(
      tsteErrorText(
        new TsteApiError("x", 401, "TSTE_AUTH_NOT_CONFIGURED"),
        "f",
      ),
    ).toMatch(/本人確認がまだ設定されていない/);
    expect(tsteErrorText(new TsteApiError("x", 500, null), "fallback")).toBe(
      "fallback",
    );
    expect(tsteErrorText(new Error("boom"), "fallback")).toBe("fallback");
    expect(tsteErrorText(null, "fallback")).toBe("fallback");
  });
});

describe("TsteNav role switch", () => {
  function stubReload() {
    const reload = vi.fn();
    vi.stubGlobal("location", { ...window.location, reload });
    return reload;
  }

  it("lists the screens the role can use and marks the current one", () => {
    render(<TsteNav current="decisions" />);
    const nav = screen.getByRole("navigation", { name: "チーム設計の画面" });
    expect(nav).toHaveTextContent("決裁（Decision Log）");
    expect(nav).not.toHaveTextContent("監査ログ");
    expect(
      screen.getByRole("link", { name: "決裁（Decision Log）" }),
    ).toHaveAttribute("aria-current", "page");
  });

  it("switches the role, stores it and reloads so no stale data stays on screen", () => {
    const reload = stubReload();
    render(<TsteNav current="scenarios" />);
    fireEvent.change(screen.getByLabelText("表示ロール"), {
      target: { value: "admin" },
    });
    expect(getTsteRole()).toBe("admin");
    expect(reload).toHaveBeenCalledTimes(1);
  });

  it("says plainly that this is a demo switch", () => {
    render(<TsteNav current="scenarios" />);
    expect(screen.getByText(/デモ用の切替です/)).toBeInTheDocument();
  });

  it("shows the stored role and actor", () => {
    setTsteIdentity("tno_hr", "hr-1");
    render(<TsteNav current="scenarios" />);
    expect(
      (screen.getByLabelText("表示ロール") as HTMLSelectElement).value,
    ).toBe("tno_hr");
    expect((screen.getByLabelText("操作者ID") as HTMLInputElement).value).toBe(
      "hr-1",
    );
  });
});
