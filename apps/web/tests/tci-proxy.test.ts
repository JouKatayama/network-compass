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
  body?: string,
) {
  const handler =
    method === "PUT"
      ? route.PUT
      : method === "DELETE"
        ? route.DELETE
        : route.GET;
  return handler(
    new Request(`http://localhost:3100/api/tci/${path}`, {
      body,
      headers,
      method,
    }),
    { params: Promise.resolve({ path: path.split("?")[0]!.split("/") }) },
  );
}

const MY_ORIGIN = { origin: "http://localhost:3100" };

describe("the TCI proxy lets through only the reads and the writes the screen uses", () => {
  it.each([
    "me/projects",
    "me/assets",
    "projects/project-demo-a/brief",
    "projects/project-demo-a/recommendations",
    "recommendations/tci-rec-0123456789abcdef/explanation",
    "projects/project-demo-a/feedback",
    "me/settings",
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
    "me/assets/asset-design-template",
    "assets",
  ])("answers 404 for GET %s without asking the API", async (path) => {
    const api = stubApi();
    expect((await call("GET", path)).status).toBe(404);
    expect(api).not.toHaveBeenCalled();
  });

  it("exposes a handler for GET, PUT and DELETE and for no other method", () => {
    const exported = Object.keys(route).filter((k) =>
      ["GET", "POST", "PUT", "PATCH", "DELETE"].includes(k),
    );
    expect(exported.sort()).toEqual(["DELETE", "GET", "PUT"]);
  });

  it.each([
    ["recommendations/tci-rec-0123456789abcdef/feedback", '{"label":"useful"}'],
    ["me/settings", '{"shownKinds":["work"]}'],
  ])("forwards PUT %s with its body and nothing else", async (path, body) => {
    const api = stubApi();
    const response = await call(
      "PUT",
      path,
      { ...MY_ORIGIN, "x-tci-actor": "member-demo-01", "x-tci-role": "member" },
      body,
    );
    expect(response.status).toBe(200);
    const [url, init] = api.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe(`http://127.0.0.1:8000/api/v1/tci/${path}`);
    expect(init.method).toBe("PUT");
    expect(init.body).toBe(body);
    expect(init.headers).toMatchObject({
      "Content-Type": "application/json",
      "x-tci-actor": "member-demo-01",
    });
  });

  it.each([
    "audit",
    "me/projects",
    "me/assets",
    "projects/project-demo-a/feedback",
    "projects/project-demo-a/brief",
    "recommendations/x/explanation",
    "settings",
    "me/settings/extra",
    "recommendations/x/feedback/extra",
    "projects/../audit",
  ])("answers 404 for PUT %s without asking the API", async (path) => {
    const api = stubApi();
    expect((await call("PUT", path, MY_ORIGIN, "{}")).status).toBe(404);
    expect(api).not.toHaveBeenCalled();
  });

  it.each([
    ["recommendations/tci-rec-0123456789abcdef/feedback", '{"label":"useful"}'],
    ["me/settings", '{"shownKinds":[]}'],
  ])("refuses PUT %s that does not come from this site", async (path, body) => {
    const api = stubApi();
    const elsewhere: Record<string, string>[] = [
      {},
      { origin: "https://evil.example" },
    ];
    for (const headers of elsewhere) {
      const response = await call("PUT", path, headers, body);
      expect(response.status).toBe(403);
    }
    expect(api).not.toHaveBeenCalled();
  });

  it("forwards DELETE of one reaction with no body, and passes the empty answer through", async () => {
    const api = vi.fn(async () => new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", api);
    const path = "recommendations/tci-rec-0123456789abcdef/feedback";
    const response = await call("DELETE", path, {
      ...MY_ORIGIN,
      "x-tci-actor": "member-demo-01",
      "x-tci-role": "member",
    });
    expect(response.status).toBe(204);
    expect(await response.text()).toBe("");
    const [url, init] = api.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe(`http://127.0.0.1:8000/api/v1/tci/${path}`);
    expect(init.method).toBe("DELETE");
    expect(init.body).toBeUndefined();
  });

  it("forwards DELETE of all the member's reactions", async () => {
    const api = vi.fn(async () => new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", api);
    const response = await call("DELETE", "me/feedback", {
      ...MY_ORIGIN,
      "x-tci-actor": "member-demo-01",
      "x-tci-role": "member",
    });
    expect(response.status).toBe(204);
    const [url, init] = api.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("http://127.0.0.1:8000/api/v1/tci/me/feedback");
    expect(init.method).toBe("DELETE");
    expect(init.body).toBeUndefined();
  });

  it("refuses a DELETE of all reactions that does not come from this site", async () => {
    const api = stubApi();
    const elsewhere: Record<string, string>[] = [
      {},
      { origin: "https://evil.example" },
    ];
    for (const headers of elsewhere) {
      expect((await call("DELETE", "me/feedback", headers)).status).toBe(403);
    }
    expect(api).not.toHaveBeenCalled();
  });

  it.each([
    "audit",
    "me/projects",
    "me/assets",
    "me/settings",
    "me/feedback/extra",
    "me/feedback/..",
    "projects/project-demo-a/feedback",
    "projects/project-demo-a/recommendations",
    "recommendations/x/explanation",
    "recommendations/x/feedback/extra",
    "recommendations/x/feedback/../../audit",
    "recommendations",
  ])("answers 404 for DELETE %s without asking the API", async (path) => {
    const api = stubApi();
    expect((await call("DELETE", path, MY_ORIGIN)).status).toBe(404);
    expect(api).not.toHaveBeenCalled();
  });

  it("refuses a DELETE that does not come from this site", async () => {
    const api = stubApi();
    const elsewhere: Record<string, string>[] = [
      {},
      { origin: "https://evil.example" },
    ];
    for (const headers of elsewhere) {
      const response = await call(
        "DELETE",
        "recommendations/tci-rec-0123456789abcdef/feedback",
        headers,
      );
      expect(response.status).toBe(403);
    }
    expect(api).not.toHaveBeenCalled();
  });

  it("carries the query string through untouched", async () => {
    const api = stubApi();
    await call("GET", "projects/project-demo-a/recommendations?x=1");
    expect((api.mock.calls[0] as unknown as [string])[0]).toContain("?x=1");
  });
});

describe("the TCI proxy and the member's own 30-day plan", () => {
  const OWN = "own-0123456789abcdef";
  const PLAN = "projects/project-demo-a/onboarding";
  const MEMBER = { "x-tci-actor": "member-demo-03", "x-tci-role": "member" };

  it("forwards the read of the plan", async () => {
    const api = stubApi();
    expect((await call("GET", PLAN, MEMBER)).status).toBe(200);
    const [url] = api.mock.calls[0] as unknown as [string];
    expect(url).toBe(`http://127.0.0.1:8000/api/v1/tci/${PLAN}`);
  });

  it.each([
    [`${PLAN}/items/goal`, '{"done":true}'],
    [`${PLAN}/own-items/${OWN}`, '{"phase":"days_4_7","text":"x"}'],
  ])("forwards PUT %s with its body and nothing else", async (path, body) => {
    const api = stubApi();
    const response = await call("PUT", path, { ...MY_ORIGIN, ...MEMBER }, body);
    expect(response.status).toBe(200);
    const [url, init] = api.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe(`http://127.0.0.1:8000/api/v1/tci/${path}`);
    expect(init.method).toBe("PUT");
    expect(init.body).toBe(body);
  });

  it.each([`${PLAN}/own-items/${OWN}`, PLAN])(
    "forwards DELETE %s with no body",
    async (path) => {
      const api = vi.fn(async () => new Response(null, { status: 204 }));
      vi.stubGlobal("fetch", api);
      const response = await call("DELETE", path, { ...MY_ORIGIN, ...MEMBER });
      expect(response.status).toBe(204);
      const [url, init] = api.mock.calls[0] as unknown as [string, RequestInit];
      expect(url).toBe(`http://127.0.0.1:8000/api/v1/tci/${path}`);
      expect(init.method).toBe("DELETE");
      expect(init.body).toBeUndefined();
    },
  );

  it.each([
    ["GET", `${PLAN}/items/goal`],
    ["GET", `${PLAN}/own-items/${OWN}`],
    ["GET", `${PLAN}/extra`],
    ["PUT", PLAN],
    ["PUT", `${PLAN}/items`],
    ["PUT", `${PLAN}/items/goal/extra`],
    ["PUT", `${PLAN}/own-items/own-short`],
    ["PUT", `${PLAN}/own-items/goal`],
    ["PUT", `${PLAN}/own-items/${OWN}/extra`],
    ["PUT", "projects/../audit/onboarding/items/x"],
    ["DELETE", `${PLAN}/items/goal`],
    ["DELETE", `${PLAN}/own-items`],
    ["DELETE", `${PLAN}/own-items/own-short`],
    ["DELETE", `${PLAN}/own-items/${OWN}/extra`],
    ["DELETE", `${PLAN}/extra`],
  ])("answers 404 for %s %s without asking the API", async (method, path) => {
    const api = stubApi();
    const body = method === "PUT" ? "{}" : undefined;
    expect((await call(method, path, MY_ORIGIN, body)).status).toBe(404);
    expect(api).not.toHaveBeenCalled();
  });

  it.each([
    ["PUT", `${PLAN}/items/goal`],
    ["PUT", `${PLAN}/own-items/${OWN}`],
    ["DELETE", `${PLAN}/own-items/${OWN}`],
    ["DELETE", PLAN],
  ])(
    "refuses %s %s that does not come from this site",
    async (method, path) => {
      const api = stubApi();
      const elsewhere: Record<string, string>[] = [
        {},
        { origin: "https://evil.example" },
      ];
      for (const headers of elsewhere) {
        const body = method === "PUT" ? "{}" : undefined;
        expect((await call(method, path, headers, body)).status).toBe(403);
      }
      expect(api).not.toHaveBeenCalled();
    },
  );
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
