// @vitest-environment node
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  SESSION_COOKIE,
  authMode,
  identityHeaders,
  originRefusal,
  sessionCookieClear,
  sessionToken,
} from "../lib/server/identity-forward";

const TOKEN = "aaa.bbb.ccc";

function req(
  method: string,
  headers: Record<string, string> = {},
  url = "http://localhost:3765/api/dfi/requests",
) {
  return new Request(url, { headers, method });
}

const OIDC = {
  NETWORK_COMPASS_DFI_AUTH: "oidc",
  NETWORK_COMPASS_TSTE_AUTH: "oidc",
};

describe("auth mode", () => {
  it("is demo unless oidc is configured for that context", () => {
    expect(authMode("dfi", {})).toBe("demo");
    expect(authMode("dfi", { NETWORK_COMPASS_DFI_AUTH: " OIDC " })).toBe(
      "oidc",
    );
    expect(authMode("tste", { NETWORK_COMPASS_DFI_AUTH: "oidc" })).toBe("demo");
    expect(authMode("dfi", { NETWORK_COMPASS_DFI_AUTH: "saml" })).toBe("demo");
  });
});

describe("session cookie", () => {
  it("yields a token only when it looks like one", () => {
    expect(
      sessionToken(req("GET", { cookie: `${SESSION_COOKIE}=${TOKEN}` })),
    ).toBe(TOKEN);
    expect(
      sessionToken(
        req("GET", { cookie: `other=1; ${SESSION_COOKIE}=${TOKEN}; x=2` }),
      ),
    ).toBe(TOKEN);
    for (const bad of ["", "abc", "a.b", "a.b.c.d", "a b.c.d", "a..c"]) {
      expect(
        sessionToken(req("GET", { cookie: `${SESSION_COOKIE}=${bad}` })),
      ).toBeNull();
    }
    expect(sessionToken(req("GET"))).toBeNull();
    expect(
      sessionToken(req("GET", { cookie: `x_${SESSION_COOKIE}=${TOKEN}` })),
    ).toBeNull();
  });
});

describe("identity headers in oidc mode", () => {
  it("sends the session as a bearer token and drops anything the browser claimed", () => {
    const headers = identityHeaders(
      req("GET", {
        cookie: `${SESSION_COOKIE}=${TOKEN}`,
        "x-dfi-actor": "demo-admin",
        "x-dfi-role": "pl",
        authorization: "Bearer forged.forged.forged",
      }),
      "dfi",
      OIDC,
    );
    expect(headers).toEqual({
      authorization: `Bearer ${TOKEN}`,
      "x-dfi-role": "pl",
    });
  });

  it("never forwards an actor, for either context", () => {
    for (const context of ["dfi", "tste"] as const) {
      const headers = identityHeaders(
        req("GET", { [`x-${context}-actor`]: "p-a" }),
        context,
        OIDC,
      );
      expect(headers).toEqual({});
    }
  });

  it("sends no authorization at all without a valid session", () => {
    const headers = identityHeaders(
      req("GET", {
        authorization: "Bearer x.y.z",
        cookie: `${SESSION_COOKIE}=bad`,
      }),
      "tste",
      OIDC,
    );
    expect(headers).toEqual({});
  });

  it("is chosen per context", () => {
    const only = { NETWORK_COMPASS_DFI_AUTH: "oidc" };
    const r = req("GET", { "x-tste-actor": "p-a", "x-tste-role": "member" });
    expect(identityHeaders(r, "tste", only)).toEqual({
      "x-tste-actor": "p-a",
      "x-tste-role": "member",
    });
  });
});

describe("identity headers in demo mode", () => {
  it("passes the claim headers outside production", () => {
    const headers = identityHeaders(
      req("GET", {
        "x-dfi-actor": "a",
        "x-dfi-role": "pl",
        "x-tste-role": "admin",
      }),
      "dfi",
      {},
    );
    expect(headers).toEqual({ "x-dfi-actor": "a", "x-dfi-role": "pl" });
  });

  it("is refused outright in production", () => {
    const env = { NODE_ENV: "production" };
    expect(
      identityHeaders(req("GET", { "x-dfi-role": "admin" }), "dfi", env),
    ).toBeNull();
    expect(
      identityHeaders(req("GET", { "x-tste-role": "admin" }), "tste", env),
    ).toBeNull();
  });

  it("still allows oidc in production", () => {
    const env = { ...OIDC, NODE_ENV: "production" };
    expect(
      identityHeaders(
        req("GET", { cookie: `${SESSION_COOKIE}=${TOKEN}` }),
        "dfi",
        env,
      ),
    ).toEqual({ authorization: `Bearer ${TOKEN}` });
  });
});

describe("origin check", () => {
  const same = { origin: "http://localhost:3765" };

  it("does not apply to reads", () => {
    for (const method of ["GET", "HEAD", "OPTIONS"]) {
      expect(originRefusal(req(method), {})).toBeNull();
    }
  });

  it("lets a state change through only from this site", () => {
    for (const method of ["POST", "PUT", "DELETE", "PATCH"]) {
      expect(originRefusal(req(method, same), {})).toBeNull();
    }
  });

  it("refuses a missing, foreign or lookalike origin", async () => {
    for (const origin of [
      undefined,
      "http://evil.example",
      "http://localhost:3766",
      "https://localhost:3765",
      "http://localhost:3765.evil.example",
      "null",
    ]) {
      const refusal = originRefusal(req("POST", origin ? { origin } : {}), {});
      expect(refusal?.status).toBe(403);
      expect(await refusal?.json()).toEqual({
        error: { code: "ORIGIN_NOT_ALLOWED" },
      });
    }
  });

  it("accepts extra origins that were configured, and only those", () => {
    const env = {
      NETWORK_COMPASS_ALLOWED_ORIGINS:
        " https://nc.example , http://other.test",
    };
    expect(
      originRefusal(req("POST", { origin: "https://nc.example" }), env),
    ).toBeNull();
    expect(
      originRefusal(req("POST", { origin: "http://other.test" }), env),
    ).toBeNull();
    expect(
      originRefusal(req("POST", { origin: "https://nc.example.evil" }), env)
        ?.status,
    ).toBe(403);
  });
});

describe("clearing the session", () => {
  afterEach(() => vi.unstubAllEnvs());

  it("expires the cookie, httpOnly and same-site", () => {
    const cookie = sessionCookieClear({});
    expect(cookie).toContain(`${SESSION_COOKIE}=;`);
    expect(cookie).toContain("Max-Age=0");
    expect(cookie).toContain("HttpOnly");
    expect(cookie).toContain("SameSite=Lax");
    expect(cookie).not.toContain("Secure");
  });

  it("is Secure in production", () => {
    expect(sessionCookieClear({ NODE_ENV: "production" })).toContain(
      "; Secure",
    );
  });
});
