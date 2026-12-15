// @vitest-environment node
import { afterEach, describe, expect, it, vi } from "vitest";

import * as route from "../app/api/dfi/[...path]/route";

afterEach(() => {
  vi.unstubAllGlobals();
});

function stub() {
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

const call = (method: string, path: string) =>
  (method === "GET" ? route.GET : route.POST)(
    new Request(`http://localhost:3100/api/dfi/${path}`, {
      headers: {
        origin: "http://localhost:3100",
        "x-dfi-actor": "m-pl",
        "x-dfi-role": "pl",
      },
      method,
      ...(method === "POST" ? { body: "{}" } : {}),
    }),
    { params: Promise.resolve({ path: path.split("/") }) },
  );

describe("the Decision Flow proxy and the rules and delegation pages", () => {
  it.each(["policies", "delegations"])("forwards GET %s", async (path) => {
    const api = stub();
    expect((await call("GET", path)).status).toBe(200);
    const [url] = api.mock.calls[0] as unknown as [string];
    expect(url).toBe(`http://127.0.0.1:8000/api/v1/dfi/${path}`);
  });

  it.each([
    ["POST", "policies"],
    ["POST", "tasks"],
    ["POST", "tasks/task-01"],
    ["POST", "tasks/task-01/plan/extra"],
    ["GET", "tasks/task-01/plan"],
    ["POST", "delegations"],
    ["GET", "policies/extra"],
    ["GET", "delegations/del-demo-1"],
    ["GET", "policy"],
    ["GET", "policies/../audit"],
  ])("answers 404 for %s %s without asking the API", async (method, path) => {
    const api = stub();
    expect((await call(method, path)).status).toBe(404);
    expect(api).not.toHaveBeenCalled();
  });

  it.each(["tasks/task-01/plan", "tasks/task-01/plan/clear"])(
    "forwards POST %s (the PL's plan of a task)",
    async (path) => {
      const api = stub();
      expect((await call("POST", path)).status).toBe(200);
      const [url] = api.mock.calls[0] as unknown as [string];
      expect(url).toBe(`http://127.0.0.1:8000/api/v1/dfi/${path}`);
    },
  );

  it("exposes no PUT, PATCH or DELETE, so a rule or a delegation cannot be changed from the browser", () => {
    const exported = Object.keys(route).filter((k) =>
      ["GET", "POST", "PUT", "PATCH", "DELETE"].includes(k),
    );
    expect(exported.sort()).toEqual(["GET", "POST"]);
  });
});
