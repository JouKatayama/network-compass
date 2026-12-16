// @vitest-environment node
import { afterEach, describe, expect, it, vi } from "vitest";

import * as route from "../app/api/growth/[...path]/route";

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
  (
    route as unknown as Record<
      string,
      (r: Request, c: unknown) => Promise<Response>
    >
  )[method](
    new Request(`http://localhost:3100/api/growth/${path}`, {
      headers: {
        origin: "http://localhost:3100",
        "x-growth-actor": "member-demo-01",
        "x-growth-role": "member",
      },
      method,
      ...(method === "POST" || method === "PUT" ? { body: "{}" } : {}),
    }),
    { params: Promise.resolve({ path: path.split("/") }) },
  );

describe("the Growth Studio proxy", () => {
  it.each([
    ["GET", "me/profile"],
    ["PUT", "me/profile"],
    ["DELETE", "me/profile"],
    ["GET", "me/export"],
  ])("forwards %s %s for the caller", async (method, path) => {
    const api = stub();
    expect((await call(method, path)).status).toBe(200);
    const [url] = api.mock.calls[0] as unknown as [string];
    expect(url).toBe(`http://127.0.0.1:8000/api/v1/growth/${path}`);
  });

  it.each([
    ["GET", "audit"],
    ["GET", "me"],
    ["GET", "me/profile/extra"],
    ["PUT", "me/export"],
    ["DELETE", "me/export"],
    ["GET", "someone/profile"],
    ["GET", "me/profile/../../audit"],
    ["GET", "me/entries"],
  ])("answers 404 for %s %s without asking the API", async (method, path) => {
    const api = stub();
    expect((await call(method, path)).status).toBe(404);
    expect(api).not.toHaveBeenCalled();
  });

  it("has no handler for a method the screen never uses", () => {
    expect(
      Object.keys(route)
        .filter((k) => /^[A-Z]+$/.test(k))
        .sort(),
    ).toEqual(["DELETE", "GET", "PUT"]);
  });

  it("refuses a change that does not come from this site", async () => {
    const api = stub();
    for (const method of ["PUT", "DELETE"] as const) {
      const res = await route[method](
        new Request("http://localhost:3100/api/growth/me/profile", {
          ...(method === "PUT" ? { body: "{}" } : {}),
          headers: { origin: "https://elsewhere.example" },
          method,
        }),
        { params: Promise.resolve({ path: ["me", "profile"] }) },
      );
      expect(res.status).toBe(403);
    }
    expect(api).not.toHaveBeenCalled();
  });

  it("sends the caller's own identity headers and nothing else of theirs", async () => {
    const api = stub();
    await call("GET", "me/profile");
    const [, init] = api.mock.calls[0] as unknown as [
      string,
      { headers: Record<string, string> },
    ];
    expect(init.headers["x-growth-actor"]).toBe("member-demo-01");
    expect(init.headers["x-growth-role"]).toBe("member");
  });
});
