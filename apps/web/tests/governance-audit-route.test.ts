// @vitest-environment node
import { afterEach, describe, expect, it, vi } from "vitest";

import * as growth from "../app/api/growth/audit/route";
import * as journal from "../app/api/journal/audit/route";
import * as dfi from "../app/api/dfi/[...path]/route";
import * as tci from "../app/api/tci/audit/route";
import * as tste from "../app/api/tste/audit/route";

afterEach(() => {
  vi.unstubAllGlobals();
});

function stub() {
  const fn = vi.fn(
    async () =>
      new Response('{"events":[]}', {
        headers: { "content-type": "application/json" },
        status: 200,
      }),
  );
  vi.stubGlobal("fetch", fn);
  return fn;
}

const ROUTES = [
  ["tste", tste],
  ["tci", tci],
  ["journal", journal],
  ["growth", growth],
] as const;

const req = (context: string, query: string) =>
  new Request(`http://localhost:3100/api/${context}/audit${query}`, {
    headers: {
      [`x-${context}-actor`]: "admin-demo",
      [`x-${context}-role`]: "admin",
    },
  });

describe("the audit routes (UI-35)", () => {
  it("dfi: forwards a bounded limit only, and refuses one out of range (FR-CMN-04.6)", async () => {
    const api = stub();
    const params = { params: Promise.resolve({ path: ["audit"] }) };
    expect((await dfi.GET(req("dfi", "?limit=50&x=1"), params)).status).toBe(
      200,
    );
    expect((api.mock.calls[0] as unknown as [string])[0]).toBe(
      "http://127.0.0.1:8000/api/v1/dfi/audit?limit=50",
    );
    for (const bad of ["0", "201", "abc", "9999"]) {
      const response = await dfi.GET(req("dfi", `?limit=${bad}`), {
        params: Promise.resolve({ path: ["audit"] }),
      });
      expect(response.status).toBe(400);
    }
    expect(api).toHaveBeenCalledTimes(1);
  });

  it.each(ROUTES)(
    "%s: forwards a bounded limit, and only the limit",
    async (context, route) => {
      const api = stub();
      expect((await route.GET(req(context, "?limit=50&x=1"))).status).toBe(200);
      const [url] = api.mock.calls[0] as unknown as [string];
      expect(url).toBe(
        `http://127.0.0.1:8000/api/v1/${context}/audit?limit=50`,
      );
      await route.GET(req(context, ""));
      expect((api.mock.calls[1] as unknown as [string])[0]).toBe(
        `http://127.0.0.1:8000/api/v1/${context}/audit?limit=100`,
      );
    },
  );

  it.each(ROUTES)(
    "%s: refuses a limit out of range without asking the API",
    async (context, route) => {
      const api = stub();
      for (const bad of ["0", "201", "-1", "abc", "1e2", "50;x", "9999"]) {
        expect((await route.GET(req(context, `?limit=${bad}`))).status).toBe(
          400,
        );
      }
      expect(api).not.toHaveBeenCalled();
    },
  );

  it.each(ROUTES)("%s: has a GET and nothing else", (_context, route) => {
    expect(Object.keys(route).filter((k) => /^[A-Z]+$/.test(k))).toEqual([
      "GET",
    ]);
  });

  it("passes the identity the browser claims, for the API to judge", async () => {
    const api = stub();
    await tci.GET(req("tci", ""));
    const [, init] = api.mock.calls[0] as unknown as [
      string,
      { headers: Record<string, string> },
    ];
    expect(init.headers["x-tci-role"]).toBe("admin");
  });
});
