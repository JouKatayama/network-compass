// @vitest-environment node
import { afterEach, describe, expect, it, vi } from "vitest";

import { GET } from "../app/api/tste/datasets/[datasetId]/export/route";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

function stub() {
  const fn = vi.fn(
    async () =>
      new Response("{}", {
        headers: {
          "content-disposition": 'attachment; filename="x.json"',
          "content-type": "application/json",
        },
        status: 200,
      }),
  );
  vi.stubGlobal("fetch", fn);
  return fn;
}

const call = (format = "json") =>
  GET(
    new Request(
      `http://localhost:3100/api/tste/datasets/ds-1/export?format=${format}`,
      { headers: { "x-tste-actor": "pl-01", "x-tste-role": "pl" } },
    ),
    { params: Promise.resolve({ datasetId: "ds-1" }) },
  );

describe("the TSTE export relay", () => {
  it("passes the file through with the caller's demo identity outside production", async () => {
    const api = stub();
    const res = await call();
    expect(res.status).toBe(200);
    expect(res.headers.get("content-disposition")).toContain("x.json");
    const [url, init] = api.mock.calls[0] as unknown as [
      string,
      { headers: Record<string, string> },
    ];
    expect(url).toBe(
      "http://127.0.0.1:8000/api/v1/tste/datasets/ds-1/export?format=json",
    );
    expect(init.headers["x-tste-role"]).toBe("pl");
  });

  it("refuses in production when no verified identity is set up, without asking the API", async () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("NETWORK_COMPASS_TSTE_AUTH", "");
    const api = stub();
    const res = await call();
    expect(res.status).toBe(401);
    expect(await res.json()).toEqual({
      error: { code: "AUTH_NOT_CONFIGURED" },
    });
    expect(api).not.toHaveBeenCalled();
  });

  it("forwards only the session token in oidc mode, never the claimed actor", async () => {
    vi.stubEnv("NETWORK_COMPASS_TSTE_AUTH", "oidc");
    const api = stub();
    await call();
    const [, init] = api.mock.calls[0] as unknown as [
      string,
      { headers: Record<string, string> },
    ];
    expect(init.headers["x-tste-actor"]).toBeUndefined();
  });

  it("rejects an unknown format", async () => {
    const api = stub();
    expect((await call("xml")).status).toBe(400);
    expect(api).not.toHaveBeenCalled();
  });
});
