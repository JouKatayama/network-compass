// @vitest-environment node
import { afterEach, describe, expect, it, vi } from "vitest";

import { GET as features } from "../app/api/tci/features/route";
import * as route from "../app/api/tci/[...path]/route";
import { authMode, identityHeaders } from "../lib/server/identity-forward";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

function stubApi() {
  const fn = vi.fn(
    async () =>
      new Response("{}", {
        headers: { "content-type": "application/json" },
        status: 200,
      }),
  );
  vi.stubGlobal("fetch", fn);
  return fn;
}

function call(
  method: string,
  path: string,
  headers: Record<string, string> = {},
) {
  return route.GET(
    new Request(`http://localhost:3100/api/tci/${path}`, { headers, method }),
    { params: Promise.resolve({ path: path.split("?")[0]!.split("/") }) },
  );
}

describe("the TCI proxy lets through only the four reads the screen uses", () => {
  it.each([
    "me/projects",
    "projects/project-demo-a/brief",
    "projects/project-demo-a/recommendations",
    "recommendations/tci-rec-0123456789abcdef/explanation",
  ])("forwards GET %s", async (path) => {
    const api = stubApi();
    const response = await call("GET", path, {
      "x-tci-actor": "member-demo-01",
      "x-tci-role": "member",
    });
    expect(response.status).toBe(200);
    expect(api).toHaveBeenCalledTimes(1);
    const [url, init] = api.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe(`http://127.0.0.1:8000/api/v1/tci/${path}`);
    expect(init.headers).toMatchObject({
      "x-tci-actor": "member-demo-01",
      "x-tci-role": "member",
    });
  });

  it.each([
    "audit",
    "projects/project-demo-a",
    "projects/project-demo-a/brief/extra",
    "projects/../audit",
    "recommendations/x/feedback",
    "settings",
  ])("answers 404 for GET %s without asking the API", async (path) => {
    const api = stubApi();
    expect((await call("GET", path)).status).toBe(404);
    expect(api).not.toHaveBeenCalled();
  });

  it("exposes no handler for anything that is not a read", () => {
    const exported = Object.keys(route).filter((k) =>
      ["POST", "PUT", "PATCH", "DELETE"].includes(k),
    );
    expect(exported).toEqual([]);
    expect(typeof route.GET).toBe("function");
  });

  it("carries the query string through untouched", async () => {
    const api = stubApi();
    await call("GET", "projects/project-demo-a/recommendations?x=1");
    expect((api.mock.calls[0] as unknown as [string])[0]).toContain("?x=1");
  });
});

describe("identity in oidc mode", () => {
  it("is read per context, so TCI can be oidc while the others stay demo", () => {
    const env = { NETWORK_COMPASS_TCI_AUTH: "oidc" };
    expect(authMode("tci", env)).toBe("oidc");
    expect(authMode("dfi", env)).toBe("demo");
    expect(authMode("tste", env)).toBe("demo");
  });

  it("drops the actor a browser names and keeps only the session as a bearer", () => {
    const request = new Request("http://localhost:3100/api/tci/me/projects", {
      headers: {
        cookie: "nc_session=aaa.bbb.ccc",
        "x-tci-actor": "member-demo-04",
        "x-tci-role": "member",
      },
    });
    expect(
      identityHeaders(request, "tci", { NETWORK_COMPASS_TCI_AUTH: "oidc" }),
    ).toEqual({ authorization: "Bearer aaa.bbb.ccc", "x-tci-role": "member" });
  });

  it("is closed in production unless oidc is configured", () => {
    const request = new Request("http://localhost:3100/api/tci/me/projects", {
      headers: { "x-tci-actor": "member-demo-01", "x-tci-role": "member" },
    });
    expect(
      identityHeaders(request, "tci", { NODE_ENV: "production" }),
    ).toBeNull();
  });
});

describe("the features route", () => {
  it.each([
    ["1", true],
    ["true", true],
    ["on", true],
    ["", false],
    ["0", false],
    ["maybe", false],
  ])("reads NETWORK_COMPASS_TCI=%s as %s", async (value, expected) => {
    vi.stubEnv("NETWORK_COMPASS_TCI", value);
    expect(await features().json()).toEqual({ tci: expected });
  });
});
