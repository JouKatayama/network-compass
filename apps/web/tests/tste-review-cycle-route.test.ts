// @vitest-environment node
import { afterEach, describe, expect, it, vi } from "vitest";

import * as route from "../app/api/tste/[...path]/route";

// ADR-024: the generic TSTE proxy relays review cycles only when this deployment turned the switch
// on, and relays the person's revocation of an acceptance. A retry key goes along with a write.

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

function call(method: "GET" | "POST", path: string, headers = {}) {
  const request = new Request(`http://localhost:3100/api/tste/${path}`, {
    ...(method === "POST" ? { body: "{}" } : {}),
    headers: {
      origin: "http://localhost:3100",
      "x-tste-role": "pl",
      ...headers,
    },
    method,
  });
  const context = { params: Promise.resolve({ path: path.split("/") }) };
  return method === "GET"
    ? route.GET(request, context)
    : route.POST(request, context);
}

describe("review cycles through the TSTE proxy", () => {
  it.each([
    ["GET", "datasets/demo-five/review-cycles/SYN-2027-W03"],
    ["POST", "datasets/demo-five/review-cycles"],
  ] as const)(
    "answers 404 for %s %s while the switch is off, without asking the API",
    async (method, path) => {
      vi.stubEnv("NETWORK_COMPASS_TSTE_REVIEW_CYCLES", "");
      const api = stubApi();
      expect((await call(method, path)).status).toBe(404);
      expect(api).not.toHaveBeenCalled();
    },
  );

  it.each([
    ["GET", "datasets/demo-five/review-cycles/SYN-2027-W03"],
    ["POST", "datasets/demo-five/review-cycles"],
  ] as const)("relays %s %s once the switch is on", async (method, path) => {
    vi.stubEnv("NETWORK_COMPASS_TSTE_REVIEW_CYCLES", "on");
    const api = stubApi();
    expect((await call(method, path)).status).toBe(200);
    const [url] = api.mock.calls[0] as unknown as [string];
    expect(url).toBe(`http://127.0.0.1:8000/api/v1/tste/${path}`);
  });

  it.each([
    "datasets/demo-five/review-cycles/SYN-2027-W03/events",
    "datasets/demo-five/review-cycles/../scenarios",
    "review-cycles/SYN-2027-W03",
  ])("answers 404 for %s even with the switch on", async (path) => {
    vi.stubEnv("NETWORK_COMPASS_TSTE_REVIEW_CYCLES", "on");
    const api = stubApi();
    expect((await call("POST", path)).status).toBe(404);
    expect(api).not.toHaveBeenCalled();
  });
});

describe("the person's revocation through the TSTE proxy", () => {
  it("relays POST me/support-requests/<id>/revoke with its retry key", async () => {
    const api = stubApi();
    const path = "me/support-requests/req-abc/revoke";
    const res = await call("POST", path, { "Idempotency-Key": "retry-0001" });
    expect(res.status).toBe(200);
    const [url, init] = api.mock.calls[0] as unknown as [
      string,
      { headers: Record<string, string> },
    ];
    expect(url).toBe(`http://127.0.0.1:8000/api/v1/tste/${path}`);
    expect(init.headers["Idempotency-Key"]).toBe("retry-0001");
  });

  it.each([
    "me/support-requests/req-abc/revoke/extra",
    "me/support-requests/revoke",
    "scenarios/run-1/support-requests/req-abc/revoke",
  ])("answers 404 for POST %s", async (path) => {
    const api = stubApi();
    expect((await call("POST", path)).status).toBe(404);
    expect(api).not.toHaveBeenCalled();
  });
});
