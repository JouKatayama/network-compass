import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { renderToString } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AppRail } from "../features/shared/app-rail";
import { mockFetch, renderWithClient } from "./tste-helpers";

let pathname = "/tste/scenarios";
vi.mock("next/navigation", () => ({
  usePathname: () => pathname,
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

const SESSION = "/api/session/status";

afterEach(() => {
  window.history.replaceState(null, "", "/");
  pathname = "/tste/scenarios";
  vi.unstubAllGlobals();
});

describe("the sign-in button in the rail", () => {
  it("is not there when this deployment does not sign people in", async () => {
    mockFetch({ [SESSION]: { login: false, signedIn: false } });
    renderWithClient(<AppRail />);
    await waitFor(() =>
      expect(screen.getByLabelText("プロフィール")).toBeInTheDocument(),
    );
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(screen.queryByText("ログイン")).not.toBeInTheDocument();
    expect(screen.queryByText("ログアウト")).not.toBeInTheDocument();
  });

  it("is not there when the status call fails or answers something else", async () => {
    mockFetch({});
    renderWithClient(<AppRail />);
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(screen.queryByText("ログイン")).not.toBeInTheDocument();
    expect(screen.queryByText("ログアウト")).not.toBeInTheDocument();
  });

  it("offers sign-in and brings the person back to the page they were on", async () => {
    mockFetch({ [SESSION]: { login: true, signedIn: false } });
    renderWithClient(<AppRail />);
    const link = await screen.findByRole("link", { name: "ログイン" });
    expect(link).toHaveAttribute(
      "href",
      `/api/session/login?returnTo=${encodeURIComponent("/tste/scenarios")}`,
    );
    expect(screen.queryByText("ログアウト")).not.toBeInTheDocument();
  });

  it("encodes the page it returns to", async () => {
    pathname = "/people/a b&c";
    mockFetch({ [SESSION]: { login: true, signedIn: false } });
    renderWithClient(<AppRail />);
    const link = await screen.findByRole("link", { name: "ログイン" });
    expect(link.getAttribute("href")).toBe(
      `/api/session/login?returnTo=${encodeURIComponent("/people/a b&c")}`,
    );
  });

  it("offers sign-out instead once a session exists, and reloads the page after it", async () => {
    const fetchMock = mockFetch({
      [SESSION]: { login: true, signedIn: true },
      "/api/session/logout": { signedOut: true },
    });
    const reload = vi.fn();
    vi.stubGlobal("location", { ...window.location, reload });
    renderWithClient(<AppRail />);
    const button = await screen.findByRole("button", { name: "ログアウト" });
    expect(
      screen.queryByRole("link", { name: "ログイン" }),
    ).not.toBeInTheDocument();
    fireEvent.click(button);
    await waitFor(() => expect(reload).toHaveBeenCalledTimes(1));
    const call = fetchMock.mock.calls.find(
      ([url]) => String(url) === "/api/session/logout",
    );
    expect(call?.[1]).toMatchObject({ method: "POST" });
  });

  it("stays on the page when signing out did not work", async () => {
    mockFetch({
      [SESSION]: { login: true, signedIn: true },
      "/api/session/logout": new Response("no", { status: 403 }),
    });
    const reload = vi.fn();
    vi.stubGlobal("location", { ...window.location, reload });
    renderWithClient(<AppRail />);
    fireEvent.click(await screen.findByRole("button", { name: "ログアウト" }));
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(reload).not.toHaveBeenCalled();
  });
});

describe("a failed sign-in", () => {
  it.each([
    ["denied", "ログインが取り消されました。"],
    ["state", "ログインを完了できませんでした。もう一度お試しください。"],
    [
      "exchange",
      "ログインできませんでした。時間をおいて、もう一度お試しください。",
    ],
  ])("explains %s in the rail", async (code, message) => {
    window.history.replaceState(null, "", `/?login_error=${code}`);
    mockFetch({ [SESSION]: { login: true, signedIn: false } });
    renderWithClient(<AppRail />);
    expect(await screen.findByRole("alert")).toHaveTextContent(message);
  });

  it("can be closed, and closing it leaves the sign-in button alone", async () => {
    window.history.replaceState(null, "", "/?login_error=denied");
    mockFetch({ [SESSION]: { login: true, signedIn: false } });
    renderWithClient(<AppRail />);
    const alert = await screen.findByRole("alert");
    fireEvent.click(within(alert).getByRole("button", { name: "閉じる" }));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "ログイン" })).toBeInTheDocument();
  });

  it("is not part of the server-rendered page, so hydration agrees with it", () => {
    window.history.replaceState(null, "", "/?login_error=state");
    const html = renderToString(
      <QueryClientProvider client={new QueryClient()}>
        <AppRail />
      </QueryClientProvider>,
    );
    expect(html).not.toContain("ログインを完了できませんでした");
    expect(html).not.toContain('role="alert"');
  });

  it("says nothing for a code it does not know", async () => {
    window.history.replaceState(null, "", "/?login_error=<script>");
    mockFetch({ [SESSION]: { login: true, signedIn: false } });
    renderWithClient(<AppRail />);
    await screen.findByRole("link", { name: "ログイン" });
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });
});

describe("the links to Team Context and Decision Flow in the rail", () => {
  const link = (name: string) => screen.queryByRole("link", { name });

  it("are not there when this deployment has not turned either on", async () => {
    mockFetch({
      "/api/dfi/features": { analytics: false, dfi: false },
      "/api/tci/features": { tci: false },
      [SESSION]: { login: false, signedIn: false },
    });
    renderWithClient(<AppRail />);
    await waitFor(() =>
      expect(screen.getByLabelText("プロフィール")).toBeInTheDocument(),
    );
    await new Promise((resolve) => setTimeout(resolve, 30));
    expect(link("チーム・案件")).toBeNull();
    expect(link("判断・業務継続")).toBeNull();
  });

  it("are not there when the feature check fails", async () => {
    mockFetch({});
    renderWithClient(<AppRail />);
    await new Promise((resolve) => setTimeout(resolve, 30));
    expect(link("チーム・案件")).toBeNull();
    expect(link("判断・業務継続")).toBeNull();
  });

  it("appear, each only for its own feature, and lead to the existing routes", async () => {
    mockFetch({
      "/api/dfi/features": { analytics: false, dfi: false },
      "/api/tci/features": { tci: true },
    });
    renderWithClient(<AppRail />);
    expect(
      await screen.findByRole("link", { name: "チーム・案件" }),
    ).toHaveAttribute("href", "/tci");
    expect(link("判断・業務継続")).toBeNull();
  });

  it("both appear when both are on, and the page in view is marked", async () => {
    pathname = "/dfi";
    mockFetch({
      "/api/dfi/features": { analytics: true, dfi: true },
      "/api/tci/features": { tci: true },
    });
    renderWithClient(<AppRail />);
    const decision = await screen.findByRole("link", {
      name: "判断・業務継続",
    });
    expect(decision).toHaveAttribute("href", "/dfi");
    expect(decision).toHaveAttribute("aria-current", "page");
    expect(
      await screen.findByRole("link", { name: "チーム・案件" }),
    ).not.toHaveAttribute("aria-current");
  });
});

describe("the menu on a small screen", () => {
  const quiet = () =>
    mockFetch({
      "/api/dfi/features": { analytics: false, dfi: false },
      "/api/tci/features": { tci: false },
    });

  it("is closed at first, and the button says it opens something", async () => {
    quiet();
    renderWithClient(<AppRail />);
    const button = await screen.findByRole("button", {
      name: "メニューを開く",
    });
    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(button.getAttribute("aria-controls")).toBeTruthy();
    expect(
      screen.getByRole("complementary", { name: "メインナビゲーション" }),
    ).toHaveAttribute("data-menu-open", "false");
  });

  it("opens, names the button as a close button, and closes again", async () => {
    quiet();
    renderWithClient(<AppRail />);
    fireEvent.click(
      await screen.findByRole("button", { name: "メニューを開く" }),
    );
    const close = screen.getByRole("button", { name: "メニューを閉じる" });
    expect(close).toHaveAttribute("aria-expanded", "true");
    expect(
      screen.getByRole("complementary", { name: "メインナビゲーション" }),
    ).toHaveAttribute("data-menu-open", "true");
    fireEvent.click(close);
    expect(
      screen.getByRole("button", { name: "メニューを開く" }),
    ).toHaveAttribute("aria-expanded", "false");
  });

  it("closes with Escape and gives the focus back to the button", async () => {
    quiet();
    renderWithClient(<AppRail />);
    const button = await screen.findByRole("button", {
      name: "メニューを開く",
    });
    fireEvent.click(button);
    fireEvent.keyDown(window, { key: "Escape" });
    const again = screen.getByRole("button", { name: "メニューを開く" });
    expect(again).toHaveAttribute("aria-expanded", "false");
    expect(again).toHaveFocus();
  });

  it("closes when a link is chosen", async () => {
    quiet();
    renderWithClient(<AppRail />);
    fireEvent.click(
      await screen.findByRole("button", { name: "メニューを開く" }),
    );
    fireEvent.click(screen.getByRole("link", { name: "マイネットワーク" }));
    expect(
      screen.getByRole("button", { name: "メニューを開く" }),
    ).toBeInTheDocument();
  });

  it("does nothing on Escape while it is closed", async () => {
    quiet();
    renderWithClient(<AppRail />);
    const button = await screen.findByRole("button", {
      name: "メニューを開く",
    });
    fireEvent.keyDown(window, { key: "Escape" });
    expect(button).not.toHaveFocus();
  });
});

describe("the navigation itself", () => {
  it("groups the links, marks exactly one as the page in view, and keeps the old pages reachable", async () => {
    pathname = "/network/health";
    mockFetch({
      "/api/dfi/features": { analytics: false, dfi: false },
      "/api/tci/features": { tci: false },
    });
    renderWithClient(<AppRail />);
    const nav = await screen.findByRole("complementary", {
      name: "メインナビゲーション",
    });
    for (const name of [
      "ホーム",
      "マイネットワーク",
      "ネットワーク状態",
      "人・知識を探す",
      "関係を深める",
      "スカウト",
      "チーム設計",
      "公開・設定",
    ]) {
      expect(within(nav).getByRole("link", { name })).toBeInTheDocument();
    }
    const current = within(nav)
      .getAllByRole("link")
      .filter((a) => a.getAttribute("aria-current") === "page");
    expect(current.map((a) => a.textContent)).toEqual(["ネットワーク状態"]);
    for (const name of [
      "ワークスペース",
      "つながりを探す",
      "チームづくり",
      "設定",
    ]) {
      expect(within(nav).getByRole("group", { name })).toBeInTheDocument();
    }
  });

  it("has no link for an area that does not exist yet", async () => {
    mockFetch({
      "/api/dfi/features": { analytics: true, dfi: true },
      "/api/tci/features": { tci: true },
    });
    renderWithClient(<AppRail />);
    const nav = await screen.findByRole("complementary", {
      name: "メインナビゲーション",
    });
    await screen.findByRole("link", { name: "判断・業務継続" });
    for (const name of [
      /成長/,
      /協働/,
      /サステナ/,
      /ガバナンス/,
      /管理/,
      /キャリア/,
    ]) {
      expect(within(nav).queryByRole("link", { name })).toBeNull();
    }
  });
});
