// @vitest-environment node
import { afterEach, describe, expect, it, vi } from "vitest";

import * as collaboration from "../app/api/collaboration-outcomes/route";
import * as interactions from "../app/api/interactions/route";
import * as sharing from "../app/api/me/profile-view-sharing/route";
import * as skillOne from "../app/api/me/skills/[skillId]/route";
import * as skills from "../app/api/me/skills/route";
import * as expand from "../app/api/network/expand/route";
import * as feedback from "../app/api/recommendations/feedback/route";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

const HOST = "http://localhost:3100";
const skill = { params: Promise.resolve({ skillId: "abc" }) };

type Case = {
  name: string;
  call: (request: Request) => Response | Promise<Response>;
  method: string;
  path: string;
  upstream: string;
};

const CASES: Case[] = [
  {
    call: collaboration.POST,
    method: "POST",
    name: "collaboration outcomes",
    path: "/api/collaboration-outcomes",
    upstream: "/api/v1/me/collaboration-outcomes",
  },
  {
    call: interactions.POST,
    method: "POST",
    name: "an interaction",
    path: "/api/interactions",
    upstream: "/api/v1/interactions",
  },
  {
    call: expand.POST,
    method: "POST",
    name: "network expansion",
    path: "/api/network/expand",
    upstream: "/api/v1/me/network/expand",
  },
  {
    call: feedback.POST,
    method: "POST",
    name: "recommendation feedback",
    path: "/api/recommendations/feedback",
    upstream: "/api/v1/me/recommendations/feedback",
  },
  {
    call: sharing.PUT,
    method: "PUT",
    name: "profile view sharing",
    path: "/api/me/profile-view-sharing",
    upstream: "/api/v1/me/profile-view-sharing",
  },
  {
    call: skills.POST,
    method: "POST",
    name: "adding a skill",
    path: "/api/me/skills",
    upstream: "/api/v1/me/skills",
  },
  {
    call: (r) => skillOne.PATCH(r, skill),
    method: "PATCH",
    name: "a skill's visibility",
    path: "/api/me/skills/abc",
    upstream: "/api/v1/me/skills/abc",
  },
  {
    call: (r) => skillOne.DELETE(r, skill),
    method: "DELETE",
    name: "removing a skill",
    path: "/api/me/skills/abc",
    upstream: "/api/v1/me/skills/abc",
  },
];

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

function request(c: Case, headers: Record<string, string>) {
  return new Request(`${HOST}${c.path}`, {
    body: c.method === "DELETE" ? undefined : "{}",
    headers,
    method: c.method,
  });
}

describe.each(CASES)("changing $name", (c) => {
  it("is refused, and nothing is sent, when the browser sends no Origin", async () => {
    const api = stubApi();
    const response = await c.call(request(c, {}));
    expect(response.status).toBe(403);
    expect(api).not.toHaveBeenCalled();
  });

  it("is refused, and nothing is sent, when the Origin is another site", async () => {
    const api = stubApi();
    const response = await c.call(request(c, { origin: "https://evil.test" }));
    expect(response.status).toBe(403);
    expect(await response.json()).toEqual({
      error: { code: "ORIGIN_NOT_ALLOWED" },
    });
    expect(api).not.toHaveBeenCalled();
  });

  it("is forwarded to the API when it comes from this site", async () => {
    const api = stubApi();
    const response = await c.call(request(c, { origin: HOST }));
    expect(response.status).toBe(200);
    expect(api).toHaveBeenCalledTimes(1);
    const [url, init] = api.mock.calls[0] as unknown as [string, RequestInit];
    expect(url.endsWith(c.upstream)).toBe(true);
    expect(init.method).toBe(c.method);
  });

  it("is forwarded when the Origin is one the operator allowed", async () => {
    vi.stubEnv("NETWORK_COMPASS_ALLOWED_ORIGINS", "http://127.0.0.1:3100");
    const api = stubApi();
    const response = await c.call(
      request(c, { origin: "http://127.0.0.1:3100" }),
    );
    expect(response.status).toBe(200);
    expect(api).toHaveBeenCalledTimes(1);
  });
});

describe("reading is not affected", () => {
  it("passes a GET with no Origin", async () => {
    const api = stubApi();
    const response = await skills.GET();
    expect(response.status).toBe(200);
    expect(api).toHaveBeenCalledTimes(1);
  });

  it("encodes a skill id so it cannot reach another path", async () => {
    const api = stubApi();
    await skillOne.DELETE(
      new Request(`${HOST}/api/me/skills/x`, {
        headers: { origin: HOST },
        method: "DELETE",
      }),
      { params: Promise.resolve({ skillId: "../tci/audit" }) },
    );
    const [url] = api.mock.calls[0] as unknown as [string];
    expect(url).toContain("/api/v1/me/skills/..%2Ftci%2Faudit");
  });
});
