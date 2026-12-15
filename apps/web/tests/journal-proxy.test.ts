// @vitest-environment node
import { afterEach, describe, expect, it, vi } from "vitest";

import * as route from "../app/api/journal/[...path]/route";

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

const ID = "jr-0123456789abcdef";

const call = (method: string, path: string) =>
  (
    route as unknown as Record<
      string,
      (r: Request, c: unknown) => Promise<Response>
    >
  )[method](
    new Request(`http://localhost:3100/api/journal/${path}`, {
      headers: {
        origin: "http://localhost:3100",
        "x-journal-actor": "member-demo-01",
        "x-journal-role": "member",
      },
      method,
      ...(method === "POST" || method === "PUT" ? { body: "{}" } : {}),
    }),
    { params: Promise.resolve({ path: path.split("/") }) },
  );

describe("the Learning Journal proxy", () => {
  it.each([
    ["GET", "me/entries"],
    ["POST", "me/entries"],
    ["PUT", `me/entries/${ID}`],
    ["DELETE", `me/entries/${ID}`],
    ["DELETE", "me/entries"],
    ["GET", "me/export"],
  ])("forwards %s %s for the caller", async (method, path) => {
    const api = stub();
    expect((await call(method, path)).status).toBe(200);
    const [url] = api.mock.calls[0] as unknown as [string];
    expect(url).toBe(`http://127.0.0.1:8000/api/v1/journal/${path}`);
  });

  it.each([
    ["GET", "audit"],
    ["GET", "me"],
    ["GET", "me/entries/extra"],
    ["GET", `me/entries/${ID}`],
    ["PUT", "me/entries"],
    ["POST", `me/entries/${ID}`],
    ["DELETE", "me/export"],
    ["PUT", "me/entries/jr-short"],
    ["PUT", `me/entries/${ID}0`],
    ["DELETE", "me/entries/jr-0123456789ABCDEF"],
    ["DELETE", "me/entries/jr-0123456789abcdeg"],
    ["GET", "someone/entries"],
    ["GET", "me/entries/../../audit"],
  ])("answers 404 for %s %s without asking the API", async (method, path) => {
    const api = stub();
    expect((await call(method, path)).status).toBe(404);
    expect(api).not.toHaveBeenCalled();
  });

  it("refuses a change that does not come from this site", async () => {
    const api = stub();
    const res = await route.POST(
      new Request("http://localhost:3100/api/journal/me/entries", {
        body: "{}",
        headers: { origin: "https://elsewhere.example" },
        method: "POST",
      }),
      { params: Promise.resolve({ path: ["me", "entries"] }) },
    );
    expect(res.status).toBe(403);
    expect(api).not.toHaveBeenCalled();
  });

  it("sends the caller's own identity headers and nothing else of theirs", async () => {
    const api = stub();
    await call("GET", "me/entries");
    const [, init] = api.mock.calls[0] as unknown as [
      string,
      { headers: Record<string, string> },
    ];
    expect(init.headers["x-journal-actor"]).toBe("member-demo-01");
    expect(init.headers["x-journal-role"]).toBe("member");
  });
});
