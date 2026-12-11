// @vitest-environment node
import { afterEach, describe, expect, it, vi } from "vitest";

import { GET as statusRoute } from "../app/api/session/status/route";
import {
  fetchSessionStatus,
  loginErrorFrom,
  signOut,
} from "../lib/api/session";
import { SESSION_COOKIE } from "../lib/server/identity-forward";

const TOKEN = "aaa.bbb.ccc";
const FLOW: Record<string, string> = {
  NETWORK_COMPASS_TSTE_AUTH: "oidc",
  NETWORK_COMPASS_OIDC_AUTHORIZE_URL: "https://idp.example.test/authorize",
  NETWORK_COMPASS_OIDC_TOKEN_URL: "https://idp.example.test/token",
  NETWORK_COMPASS_OIDC_CLIENT_ID: "nc-web",
  NETWORK_COMPASS_OIDC_REDIRECT_URI:
    "https://nc.example.test/api/session/callback",
};

function configure(overrides: Record<string, string> = {}) {
  for (const [name, value] of Object.entries({ ...FLOW, ...overrides }))
    vi.stubEnv(name, value);
}

function ask(cookie?: string) {
  return statusRoute(
    new Request("https://nc.example.test/api/session/status", {
      headers: cookie ? { cookie } : {},
    }),
  );
}

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("the status route", () => {
  it("says there is no sign-in here until oidc and the whole flow are configured", async () => {
    vi.stubEnv("NETWORK_COMPASS_TSTE_AUTH", "");
    vi.stubEnv("NETWORK_COMPASS_DFI_AUTH", "");
    expect(await (await ask()).json()).toEqual({
      login: false,
      signedIn: false,
    });
    configure({ NETWORK_COMPASS_OIDC_CLIENT_ID: "" });
    expect(await (await ask()).json()).toEqual({
      login: false,
      signedIn: false,
    });
  });

  it("offers sign-in when it is configured and nobody is signed in", async () => {
    configure();
    expect(await (await ask()).json()).toEqual({
      login: true,
      signedIn: false,
    });
    expect(await (await ask("other=1")).json()).toEqual({
      login: true,
      signedIn: false,
    });
  });

  it("knows a browser holds a session, without ever returning the token", async () => {
    configure();
    const response = await ask(`${SESSION_COOKIE}=${TOKEN}`);
    const text = await response.text();
    expect(JSON.parse(text)).toEqual({ login: true, signedIn: true });
    expect(text).not.toContain(TOKEN);
    expect(response.headers.get("cache-control")).toBe("no-store");
  });

  it("does not count a cookie that is not shaped like a token", async () => {
    configure();
    for (const bad of ["", "abc", "a.b", "a.b.c.d"]) {
      expect(await (await ask(`${SESSION_COOKIE}=${bad}`)).json()).toEqual({
        login: true,
        signedIn: false,
      });
    }
  });
});

function answer(body: unknown, status = 200) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(JSON.stringify(body), { status })),
  );
}

describe("reading the status in the browser", () => {
  it("shows the button only on a clear yes", async () => {
    answer({ login: true, signedIn: false });
    expect(await fetchSessionStatus()).toEqual({
      login: true,
      signedIn: false,
    });
    answer({ login: true, signedIn: true });
    expect(await fetchSessionStatus()).toEqual({ login: true, signedIn: true });
  });

  it("treats anything else as no sign-in", async () => {
    const off = { login: false, signedIn: false };
    for (const body of [
      { login: false, signedIn: true },
      { login: "true", signedIn: true },
      { signedIn: true },
      [],
      null,
      "x",
      { nodes: [], edges: [] },
    ]) {
      answer(body);
      expect(await fetchSessionStatus()).toEqual(off);
    }
    answer({ login: true, signedIn: true }, 500);
    expect(await fetchSessionStatus()).toEqual(off);
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => Promise.reject(new Error("offline"))),
    );
    expect(await fetchSessionStatus()).toEqual(off);
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response("not json")),
    );
    expect(await fetchSessionStatus()).toEqual(off);
  });

  it("signs out with a POST and reports whether it worked", async () => {
    const ok = vi.fn(async () => new Response("{}", { status: 200 }));
    vi.stubGlobal("fetch", ok);
    expect(await signOut()).toBe(true);
    expect(ok).toHaveBeenCalledWith("/api/session/logout", { method: "POST" });
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response("no", { status: 403 })),
    );
    expect(await signOut()).toBe(false);
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => Promise.reject(new Error("offline"))),
    );
    expect(await signOut()).toBe(false);
  });
});

describe("the reason a sign-in failed", () => {
  it("accepts only the three codes the sign-in route sends", () => {
    for (const code of ["denied", "state", "exchange"]) {
      expect(loginErrorFrom(`?login_error=${code}`)).toBe(code);
    }
    for (const bad of [
      "",
      "?",
      "?login_error=",
      "?login_error=nope",
      "?login_error=<b>x</b>",
      "?x=state",
    ]) {
      expect(loginErrorFrom(bad)).toBeNull();
    }
    expect(loginErrorFrom("?a=1&login_error=state&b=2")).toBe("state");
  });
});
