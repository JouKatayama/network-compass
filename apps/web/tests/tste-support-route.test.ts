// @vitest-environment node
import { afterEach, describe, expect, it, vi } from "vitest";

import * as route from "../app/api/tste/[...path]/route";

// UI-27: the person-facing TSTE proxy lets the sender's "withdraw" through, and nothing near it.

afterEach(() => {
  vi.unstubAllGlobals();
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

function post(path: string) {
  return route.POST(
    new Request(`http://localhost:3100/api/tste/${path}`, {
      body: "{}",
      headers: { origin: "http://localhost:3100", "x-tste-role": "pl" },
      method: "POST",
    }),
    { params: Promise.resolve({ path: path.split("/") }) },
  );
}

describe("withdrawing a support request through the TSTE proxy", () => {
  it("forwards POST scenarios/<run>/support-requests/<id>/withdraw", async () => {
    const api = stubApi();
    const path = "scenarios/run-1/support-requests/req-abc/withdraw";
    expect((await post(path)).status).toBe(200);
    const [url] = api.mock.calls[0] as unknown as [string];
    expect(url).toBe(`http://127.0.0.1:8000/api/v1/tste/${path}`);
  });

  it.each([
    "scenarios/run-1/support-requests/req-abc",
    "scenarios/run-1/support-requests/req-abc/withdraw/extra",
    "scenarios/run-1/support-requests/withdraw",
    "scenarios/run-1/support-requests/../withdraw",
    "me/support-requests/req-abc/withdraw",
  ])("answers 404 for POST %s without asking the API", async (path) => {
    const api = stubApi();
    expect((await post(path)).status).toBe(404);
    expect(api).not.toHaveBeenCalled();
  });
});
